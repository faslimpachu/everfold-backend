import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.models import Notification
from apps.notifications.providers import DeliveryError
from apps.notifications.services import create_order_notifications, send_notification
from apps.orders.models import Order

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _email_and_whatsapp(settings):
    """These tests cover the two-channel setup (NOTIFICATION_CHANNELS=whatsapp,email)."""
    settings.NOTIFICATION_CHANNELS = ["whatsapp", "email"]
    settings.WHATSAPP_UPDATES_REQUIRED = False


@pytest.fixture
def order():
    user = User.objects.create(phone="+919800000099")
    return Order.objects.create(user=user, subtotal=799, total=878, customer_name="Ravi", email="ravi@example.com", phone=user.phone,
                                whatsapp_opt_in=False, terms_accepted_at=timezone.now(), rights_declaration_accepted_at=timezone.now(),
                                idempotency_key="n" * 16, cart_fingerprint="f")


def test_whatsapp_requires_opt_in(order):
    created = create_order_notifications(order, "order_confirmation")
    assert [n.channel for n in created] == ["email"]
    order.whatsapp_opt_in = True
    order.save()
    assert create_order_notifications(order, "order_confirmation")[0].channel == "whatsapp"  # email deduped, whatsapp new


def test_failed_channel_retries_independently(order, monkeypatch):
    order.whatsapp_opt_in = True
    order.save()
    email, wa = sorted(create_order_notifications(order, "order_confirmation"), key=lambda n: n.channel)

    class Broken:
        name = "broken"

        def send_template(self, *a, **k):
            raise DeliveryError("provider down")

    monkeypatch.setattr("apps.notifications.services.get_whatsapp_provider", lambda: Broken())
    send_notification(email)
    send_notification(wa)
    email.refresh_from_db()
    wa.refresh_from_db()
    assert email.status == "sent"
    assert wa.status == "failed" and wa.next_retry_at is not None and wa.attempts == 1
    order.refresh_from_db()
    assert order.status == "pending_payment"  # a notification failure never changes the order


def test_email_renders_order_details(order, monkeypatch):
    sent = {}

    class Capture:
        name = "capture"

        def send(self, to, subject, text, html):
            sent.update(to=to, subject=subject, text=text, html=html)
            from apps.notifications.providers import DeliveryResult

            return DeliveryResult("capture", "1")

    monkeypatch.setattr("apps.notifications.services.get_email_provider", lambda: Capture())
    n = create_order_notifications(order, "order_confirmation")[0]
    send_notification(n)
    assert order.number in sent["subject"] and "Ravi" in sent["text"] and "/track/" in sent["text"]
    assert Notification.objects.get(pk=n.pk).status == "sent"
