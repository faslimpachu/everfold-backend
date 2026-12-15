"""Staff sign-in with a WhatsApp code (+ authenticator when set up), and shop sign-ins never carrying admin rights."""
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models import AuthSession, OTPChallenge, User
from apps.audit.models import AuditLog
from common import totp

pytestmark = pytest.mark.django_db
PHONE = "9812300021"


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def staff():
    return User.objects.create(phone=f"+91{PHONE}", is_staff=True, is_superuser=True, staff_role="super_admin")


def request_code(c, phone=PHONE):
    return c.post("/api/v1/auth/staff/otp/request/", {"phone": phone})


def verify(c, code="123456", authenticator_code="", phone=PHONE):
    return c.post("/api/v1/auth/staff/otp/verify/", {"phone": phone, "code": code, "authenticator_code": authenticator_code})


def test_whatsapp_code_signs_staff_in_with_a_short_admin_session(client, staff):
    assert request_code(client).status_code == 200
    r = verify(client)
    assert r.status_code == 200, r.content
    assert "dashboard.view" in r.json()["user"]["permissions"] or r.json()["user"]["permissions"]
    assert client.get("/api/v1/admin/products/").status_code == 200
    session = AuthSession.objects.get(user=staff, revoked_at__isnull=True)
    assert session.is_staff_session and session.expires_at < timezone.now() + timedelta(hours=13)
    assert AuditLog.objects.filter(action="auth.staff_login", changes__method="whatsapp_code").exists()
    # the code works once
    assert verify(client).status_code == 400


def test_shop_sign_in_by_a_staff_member_gives_no_admin_access(client, staff):
    assert client.post("/api/v1/auth/otp/request/", {"phone": PHONE}).status_code == 200
    r = client.post("/api/v1/auth/otp/verify/", {"phone": PHONE, "code": "123456"})
    assert r.status_code == 200
    assert r.json()["user"]["permissions"] == []
    assert client.get("/api/v1/admin/products/").status_code in (401, 403)
    assert client.get("/api/v1/auth/me/").json()["permissions"] == []


def test_a_shop_code_does_not_work_for_staff_sign_in(client, staff):
    client.post("/api/v1/auth/otp/request/", {"phone": PHONE})  # customer code, not a staff one
    assert verify(client).status_code == 400
    assert not AuthSession.objects.filter(user=staff).exists()


def test_non_staff_numbers_get_the_same_answer_and_no_usable_code(client):
    r = request_code(client, "9812300022")
    assert r.status_code == 200 and "If this number belongs to a staff account" in r.json()["message"]
    assert not OTPChallenge.objects.filter(phone="+919812300022", purpose="staff", consumed_at__isnull=True).exists()
    assert verify(client, phone="9812300022").status_code == 400


def test_wrong_codes_lock_the_number(client, staff):
    request_code(client)
    for _ in range(5):
        assert verify(client, code="000000").status_code == 400
    r = verify(client)
    assert r.status_code == 429 and r.json()["error"]["code"] == "staff_login_locked"
    assert request_code(client).status_code == 429


def test_authenticator_is_also_required_when_set_up(client, staff):
    staff.totp_secret = totp.new_secret()
    staff.totp_enabled_at = timezone.now()
    staff.save()
    request_code(client)
    r = verify(client)
    assert r.status_code == 400 and r.json()["error"]["code"] == "authenticator_required"
    assert verify(client, authenticator_code="000000").json()["error"]["code"] == "authenticator_incorrect"
    good = totp._code(staff.totp_secret, totp.current_step())
    r = verify(client, authenticator_code=good)
    assert r.status_code == 200, r.content
    assert client.get("/api/v1/admin/products/").status_code == 200


def test_authenticator_can_be_made_mandatory(client, staff, settings):
    settings.STAFF_REQUIRE_AUTHENTICATOR = True
    request_code(client)
    r = verify(client)
    assert r.status_code == 403 and r.json()["error"]["code"] == "authenticator_setup_required"


def test_disabled_staff_cannot_sign_in(client, staff):
    request_code(client)
    User.objects.filter(pk=staff.pk).update(is_active=False)
    assert verify(client).status_code == 400


def test_development_test_numbers_get_the_test_code_and_no_message(client, staff, settings, monkeypatch):
    settings.OTP_TEST_MODE = False
    settings.OTP_TEST_NUMBERS = [PHONE]
    sent = []
    monkeypatch.setattr("apps.accounts.services.get_sms_provider", lambda: type("P", (), {"send_otp": lambda self, p, c: sent.append(p)})())
    r = request_code(client)
    assert r.status_code == 200 and r.json()["test_mode"] is True and sent == []
    assert verify(client).status_code == 200


def test_staff_can_sign_in_while_ordering_is_off(client, staff, settings):
    settings.COMMERCE_ENABLED = False
    assert client.post("/api/v1/auth/otp/request/", {"phone": PHONE}).status_code == 404  # shop sign-in is off
    assert request_code(client).status_code == 200
    assert verify(client).status_code == 200
