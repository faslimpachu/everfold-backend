"""Customer email comes from care@everfolds.shop; WhatsApp updates go to the number verified at sign-in."""
import email
import socket
import subprocess
import sys
import threading
from email import policy
from pathlib import Path
from unittest import mock

import pytest
from django.utils import timezone

from apps.accounts.models import CustomerProfile, User
from apps.notifications.providers import DeliveryError, ResendEmail, SMTPEmail
from apps.notifications.services import create_order_notifications, eligible_channels, send_notification
from apps.orders.models import Order, OrderAddress

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _email_and_whatsapp(settings):
    """These tests cover the two-channel setup (NOTIFICATION_CHANNELS=whatsapp,email)."""
    settings.NOTIFICATION_CHANNELS = ["whatsapp", "email"]
    settings.WHATSAPP_UPDATES_REQUIRED = False
API_DIR = Path(__file__).resolve().parents[3]


class FakeSMTP:
    """A tiny SMTP server on localhost: records each message, or refuses logins when reject_auth is set."""

    def __init__(self, reject_auth=False):
        self.reject_auth = reject_auth
        self.messages: list[dict] = []
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        conn, _ = self.sock.accept()
        f = conn.makefile("rwb")

        def reply(line):
            f.write(line.encode() + b"\r\n")
            f.flush()

        reply("220 fake ESMTP")
        mail_from, rcpts = "", []
        while True:
            line = f.readline().decode().rstrip("\r\n")
            cmd = line.upper()
            if not line or cmd.startswith("QUIT"):
                reply("221 bye")
                break
            if cmd.startswith(("EHLO", "HELO")):
                reply("250-fake")
                reply("250 AUTH PLAIN LOGIN")
            elif cmd.startswith("AUTH"):
                reply("535 5.7.8 Authentication failed" if self.reject_auth else "235 2.7.0 OK")
            elif cmd.startswith("MAIL FROM"):
                mail_from = line.split(":", 1)[1].strip().split()[0].strip("<>")
                reply("250 OK")
            elif cmd.startswith("RCPT TO"):
                rcpts.append(line.split(":", 1)[1].strip().strip("<>"))
                reply("250 OK")
            elif cmd == "DATA":
                reply("354 go ahead")
                data = b""
                while not data.endswith(b"\r\n.\r\n"):
                    data += f.readline()
                self.messages.append({"from": mail_from, "to": rcpts,
                                      "message": email.message_from_bytes(data[:-5], policy=policy.default)})
                reply("250 queued")
            else:
                reply("250 OK")
        conn.close()
        self.sock.close()


@pytest.fixture
def smtp_settings(settings):
    settings.EMAIL_PROVIDER = "smtp"
    settings.DEFAULT_FROM_EMAIL = "Everfold <care@everfolds.shop>"
    settings.EMAIL_REPLY_TO = "care@everfolds.shop"
    settings.EMAIL_HOST = "127.0.0.1"
    settings.EMAIL_USE_TLS = False
    settings.EMAIL_USE_SSL = False
    settings.EMAIL_HOST_USER = ""
    settings.EMAIL_HOST_PASSWORD = ""
    return settings


@pytest.fixture
def order():
    user = User.objects.create(phone="+919800000111")
    o = Order.objects.create(user=user, subtotal=799, total=878, customer_name="Ravi", email="ravi@example.com", phone="+919800000222",
                             whatsapp_opt_in=True, terms_accepted_at=timezone.now(), rights_declaration_accepted_at=timezone.now(),
                             idempotency_key="d" * 16, cart_fingerprint="f")
    OrderAddress.objects.create(order=o, full_name="Ravi", phone="9800000333", line1="1 Test Street", city="Kochi", state="Kerala", pincode="682036")
    return o


def test_defaults_send_from_care_mailbox():
    from django.conf import settings

    assert settings.DEFAULT_FROM_EMAIL == "Everfold <care@everfolds.shop>"
    assert settings.EMAIL_REPLY_TO == "care@everfolds.shop"


def test_order_confirmation_email_over_real_smtp(smtp_settings, order):
    server = FakeSMTP()
    smtp_settings.EMAIL_PORT = server.port
    n = next(x for x in create_order_notifications(order, "order_confirmation") if x.channel == "email")
    send_notification(n)
    assert n.status == "sent", n.last_error
    assert n.provider == "smtp" and n.provider_message_id.endswith("@everfolds.shop>")
    [sent] = server.messages
    assert sent["from"] == "care@everfolds.shop"  # envelope sender
    assert sent["to"] == ["ravi@example.com"]
    msg = sent["message"]
    assert msg["From"] == "Everfold <care@everfolds.shop>"
    assert msg["Reply-To"] == "care@everfolds.shop"
    assert order.number in msg["Subject"]
    assert msg.get_body(("html",)) is not None and msg.get_body(("plain",)) is not None
    assert order.number in msg.get_body(("plain",)).get_content()


def test_smtp_login_failure_is_explained_and_not_retried(smtp_settings):
    server = FakeSMTP(reject_auth=True)
    smtp_settings.EMAIL_PORT = server.port
    smtp_settings.EMAIL_HOST_USER = "care@everfolds.shop"
    smtp_settings.EMAIL_HOST_PASSWORD = "wrong"
    with pytest.raises(DeliveryError) as err:
        SMTPEmail().send("ravi@example.com", "s", "t", "")
    assert "login failed" in str(err.value) and err.value.retryable is False
    assert "wrong" not in str(err.value)


def test_smtp_not_configured(smtp_settings):
    smtp_settings.EMAIL_HOST = ""
    with pytest.raises(DeliveryError, match="not configured"):
        SMTPEmail().send("ravi@example.com", "s", "t", "")


def test_smtp_password_missing_is_explained(smtp_settings):
    smtp_settings.EMAIL_HOST_USER = "care@everfolds.shop"
    smtp_settings.EMAIL_HOST_PASSWORD = ""
    assert SMTPEmail().is_configured() is False
    with pytest.raises(DeliveryError, match="password missing"):
        SMTPEmail().send("ravi@example.com", "s", "t", "")


def test_resend_uses_care_sender_and_reply_to(settings):
    settings.RESEND_API_KEY = "re_test"
    settings.DEFAULT_FROM_EMAIL = "Everfold <care@everfolds.shop>"
    settings.EMAIL_REPLY_TO = "care@everfolds.shop"
    ok = mock.Mock(status_code=200, json=lambda: {"id": "em_1"})
    with mock.patch("apps.notifications.providers.requests.post", return_value=ok) as post:
        assert ResendEmail().send("ravi@example.com", "Subject", "text", "<p>html</p>").message_id == "em_1"
    body = post.call_args.kwargs["json"]
    assert body["from"] == "Everfold <care@everfolds.shop>" and body["reply_to"] == ["care@everfolds.shop"]


def test_whatsapp_goes_to_verified_signin_number(order):
    assert eligible_channels(order) == {"email": "ravi@example.com", "whatsapp": "+919800000111"}
    wa = next(x for x in create_order_notifications(order, "order_confirmation") if x.channel == "whatsapp")
    assert wa.recipient == "+919800000111"  # not the typed checkout number or the delivery address number


def test_whatsapp_falls_back_to_order_phone_without_account_phone(order):
    order.user.phone = ""
    order.user.save()
    order.refresh_from_db()
    assert eligible_channels(order)["whatsapp"] == "+919800000222"


def test_no_whatsapp_without_opt_in(order):
    order.whatsapp_opt_in = False
    order.save()
    assert "whatsapp" not in eligible_channels(order)


def test_checkout_choice_is_remembered(client):
    client.login("9876500777")
    me = client.get("/api/v1/auth/me/").json()
    assert me["whatsapp_opt_in"] is False and me["whatsapp_opt_in_decided"] is False  # undecided: checkout pre-selects WhatsApp
    r = client.patch("/api/v1/auth/me/", {"whatsapp_opt_in": True})
    assert r.status_code == 200 and r.json()["whatsapp_opt_in_decided"] is True
    r = client.patch("/api/v1/auth/me/", {"whatsapp_opt_in": False})
    assert r.json()["whatsapp_opt_in"] is False and r.json()["whatsapp_opt_in_decided"] is True  # a "no" is remembered
    profile = CustomerProfile.objects.get(user__phone="+919876500777")
    assert profile.whatsapp_opt_in_at is not None


def test_env_file_empty_value_with_comment(tmp_path):
    env = tmp_path / ".env"
    env.write_text("EMAIL_HOST_USER=                   # usually the full address\nEMAIL_PORT=465   # SSL\n"
                   'DEFAULT_FROM_EMAIL="Everfold <care@everfolds.shop>"\n', encoding="utf-8")
    code = ("import os, sys; sys.modules.pop('pytest', None); from common.env import load_env_file; load_env_file(sys.argv[1]); "
            "print(repr(os.environ['EMAIL_HOST_USER']), os.environ['EMAIL_PORT'], os.environ['DEFAULT_FROM_EMAIL'])")
    clean = {k: v for k, v in __import__("os").environ.items() if k not in ("EMAIL_HOST_USER", "EMAIL_PORT", "DEFAULT_FROM_EMAIL", "ENVIRONMENT")}
    out = subprocess.run([sys.executable, "-c", code, str(env)], cwd=API_DIR, env=clean, capture_output=True, text=True, check=True).stdout
    assert out.strip() == "'' 465 Everfold <care@everfolds.shop>"


@pytest.mark.parametrize(("env", "error"), [
    ({"EMAIL_PROVIDER": "smpt"}, "EMAIL_PROVIDER must be"),
    ({"EMAIL_PORT": "465", "EMAIL_USE_TLS": "true"}, "Set only one"),
    ({"COMMERCE_ENABLED": "true", "NOTIFICATION_CHANNELS": "whatsapp,email", "EMAIL_PROVIDER": "console", "WHATSAPP_PROVIDER": "meta"},
     "set EMAIL_PROVIDER to smtp"),
    ({"COMMERCE_ENABLED": "true", "WHATSAPP_PROVIDER": "console"}, "set WHATSAPP_PROVIDER=meta"),
    ({"NOTIFICATION_CHANNELS": "sms"}, "NOTIFICATION_CHANNELS must list"),
])
def test_settings_refuse_broken_email_config(env, error):
    base = {"ENVIRONMENT": "production", "DEBUG": "false", "DJANGO_SECRET_KEY": "x" * 60, "ALLOWED_HOSTS": "api.example.com",
            "DATABASE_URL": "postgresql://u:p@localhost:5432/db", "PAYMENT_PROVIDER": "razorpay", "RAZORPAY_KEY_ID": "rzp_test_x",
            "RAZORPAY_KEY_SECRET": "y", "RAZORPAY_WEBHOOK_SECRET": "z", "REDIS_URL": "redis://localhost:6379/0",
            "PRIVATE_STORAGE_BACKEND": "s3", "S3_BUCKET": "b", "S3_ACCESS_KEY_ID": "k", "S3_SECRET_ACCESS_KEY": "s", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
            "PATH": __import__("os").environ.get("PATH", "")}
    code = ("import sys; sys.modules['pytest'] = None; import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'\n"
            "from django.conf import settings\ntry:\n    settings.EMAIL_PROVIDER\nexcept Exception as e:\n    print(type(e).__name__, e)")
    out = subprocess.run([sys.executable, "-c", code], cwd=API_DIR, env=base | env, capture_output=True, text=True).stdout
    assert error in out, out
