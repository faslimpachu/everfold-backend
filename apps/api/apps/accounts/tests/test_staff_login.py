import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User
from common import totp

PHONE = "+919812300011"
PASSWORD = "correct horse battery staple"


@pytest.fixture
def staff(db):
    u = User.objects.create(phone=PHONE, is_staff=True, is_superuser=True, staff_role="super_admin")
    u.set_password(PASSWORD)
    u.totp_secret = totp.new_secret()
    from django.utils import timezone

    u.totp_enabled_at = timezone.now()
    u.save()
    return u


def login(client, phone="9812300011", password=PASSWORD, code=""):
    return client.post("/api/v1/auth/staff/login/", {"phone": phone, "password": password, "code": code}, format="json")


def code_for(user, offset=0):
    return totp._code(user.totp_secret, totp.current_step() + offset)


def test_totp_matches_rfc6238_vector():
    # RFC 6238 appendix B, SHA-1 secret "12345678901234567890" at T=59 -> 94287082 (last 6 digits)
    import base64

    secret = base64.b32encode(b"12345678901234567890").decode()
    assert totp.match_step(secret, "287082", now=59, window=0) == 1


@pytest.mark.django_db
def test_staff_login_success_sets_session_and_reaches_admin(staff):
    c = APIClient()
    r = login(c, code=code_for(staff))
    assert r.status_code == 200, r.content
    assert r.json()["user"]["is_staff"] is True
    assert "totp" not in r.content.decode()
    assert c.get("/api/v1/admin/products/").status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("bad", ["password", "code", "phone"])
def test_staff_login_failures_share_one_message(staff, bad):
    kw = {"code": code_for(staff)}
    if bad == "password":
        kw["password"] = "wrong password here"
    elif bad == "code":
        kw["code"] = str((int(code_for(staff)) + 1) % 1000000).zfill(6)
    else:
        kw["phone"] = "9812300099"
    r = login(APIClient(), **kw)
    assert r.status_code == 400
    assert r.json()["error"]["message"] == "Incorrect phone number, password or authenticator code."


@pytest.mark.django_db
def test_code_cannot_be_reused(staff):
    code = code_for(staff)
    assert login(APIClient(), code=code).status_code == 200
    assert login(APIClient(), code=code).status_code == 400


@pytest.mark.django_db
def test_customer_and_unenrolled_staff_cannot_use_password_login(staff):
    cust = User.objects.create(phone="+919812300012")
    cust.set_password(PASSWORD)
    cust.save()
    assert login(APIClient(), phone="9812300012", code="123456").status_code == 400
    staff.totp_enabled_at = None
    staff.save()
    assert login(APIClient(), code=code_for(staff)).status_code == 400


@pytest.mark.django_db
def test_lockout_after_repeated_failures(staff):
    c = APIClient()
    for _ in range(5):
        assert login(c, password="nope nope nope").status_code == 400
    r = login(c, code=code_for(staff))  # right details, still locked
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "staff_login_locked"


@pytest.mark.django_db
def test_create_admin_command_sets_password_and_key(monkeypatch, capsys):
    monkeypatch.setattr("getpass.getpass", lambda prompt="": PASSWORD)
    call_command("create_admin", "--phone", "9812300013", "--name", "Owner")
    u = User.objects.get(phone="+919812300013")
    assert u.is_staff and u.is_superuser and u.check_password(PASSWORD) and u.totp_enabled_at and u.totp_secret
    assert u.totp_secret in capsys.readouterr().out
    assert login(APIClient(), phone="9812300013", code=code_for(u)).status_code == 200


@pytest.mark.django_db
def test_create_admin_rejects_short_password(monkeypatch):
    from django.core.management.base import CommandError

    monkeypatch.setattr("getpass.getpass", lambda prompt="": "short")
    with pytest.raises(CommandError):
        call_command("create_admin", "--phone", "9812300014")
