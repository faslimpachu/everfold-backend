import pytest
from django.test import override_settings

from apps.accounts.models import AuthSession, OTPChallenge, User

pytestmark = pytest.mark.django_db


def test_otp_login_creates_user_and_session(client):
    user = client.login("9876500001")
    assert user["phone"] == "+919876500001"
    assert User.objects.filter(phone="+919876500001").exists()
    assert AuthSession.objects.filter(user__phone="+919876500001", revoked_at__isnull=True).count() == 1
    me = client.get("/api/v1/auth/me/")
    assert me.status_code == 200 and me.json()["phone"] == "+919876500001"


def test_otp_is_hashed_not_stored_in_plaintext(client):
    client.post("/api/v1/auth/otp/request/", {"phone": "9876500002"})
    challenge = OTPChallenge.objects.get(phone="+919876500002")
    assert "123456" not in challenge.code_hash


def test_invalid_phone_rejected(client):
    r = client.post("/api/v1/auth/otp/request/", {"phone": "12345"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_phone"


def test_wrong_code_counts_attempts_and_locks(client):
    client.post("/api/v1/auth/otp/request/", {"phone": "9876500003"})
    for _ in range(5):
        r = client.post("/api/v1/auth/otp/verify/", {"phone": "9876500003", "code": "000000"})
        assert r.status_code == 400
    r = client.post("/api/v1/auth/otp/verify/", {"phone": "9876500003", "code": "123456"})
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "otp_locked"


def test_resend_cooldown(client):
    assert client.post("/api/v1/auth/otp/request/", {"phone": "9876500004"}).status_code == 200
    r = client.post("/api/v1/auth/otp/request/", {"phone": "9876500004"})
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "otp_cooldown"


@override_settings(OTP_MAX_PER_PHONE_PER_HOUR=2, OTP_RESEND_COOLDOWN_SECONDS=0)
def test_hourly_cap_per_phone(client):
    for _ in range(2):
        assert client.post("/api/v1/auth/otp/request/", {"phone": "9876500013"}).status_code == 200
    r = client.post("/api/v1/auth/otp/request/", {"phone": "9876500013"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "otp_rate_limited"


@override_settings(OTP_TTL_SECONDS=-1)
def test_expired_code_rejected(client):
    client.post("/api/v1/auth/otp/request/", {"phone": "9876500005"})
    r = client.post("/api/v1/auth/otp/verify/", {"phone": "9876500005", "code": "123456"})
    assert r.json()["error"]["code"] == "otp_expired"


def test_csrf_required_for_unsafe_requests():
    from rest_framework.test import APIClient

    raw = APIClient(enforce_csrf_checks=True)
    r = raw.post("/api/v1/auth/otp/request/", {"phone": "9876500006"}, format="json")
    assert r.status_code == 403


def test_logout_revokes_session(client):
    client.login("9876500007")
    assert client.post("/api/v1/auth/logout/").status_code == 204
    assert client.get("/api/v1/auth/me/").status_code in (401, 403)
    assert AuthSession.objects.filter(user__phone="+919876500007", revoked_at__isnull=False).exists()


def test_disabled_account_cannot_login(client):
    User.objects.create(phone="+919876500008", is_active=False)
    client.post("/api/v1/auth/otp/request/", {"phone": "9876500008"})
    r = client.post("/api/v1/auth/otp/verify/", {"phone": "9876500008", "code": "123456"})
    assert r.status_code == 403


def test_addresses_are_private(client, other_client):
    client.login("9876500009")
    r = client.post("/api/v1/addresses/", {"full_name": "Asha Nair", "phone": "9876500009", "line1": "12 MG Road", "city": "Kochi",
                                           "state": "Kerala", "pincode": "682001"})
    assert r.status_code == 201, r.content
    address_id = r.json()["id"]
    other_client.login("9876500010")
    assert other_client.get(f"/api/v1/addresses/{address_id}/").status_code == 404
    assert other_client.get("/api/v1/addresses/").json() == []


def test_staff_permissions_are_role_based(client):
    content = User.objects.create(phone="+919876500011", is_staff=True, staff_role="content_manager")
    client.login("9876500011")
    assert client.get("/api/v1/admin/orders/").status_code == 403
    assert client.get("/api/v1/admin/products/").status_code == 200
    assert content.is_staff


def test_customers_cannot_reach_admin_api(client):
    client.login("9876500012")
    assert client.get("/api/v1/admin/dashboard/").status_code == 403


@pytest.mark.django_db
def test_me_optional_probe_returns_204_for_guests(client):
    assert client.get("/api/v1/auth/me/").status_code in (401, 403)
    assert client.get("/api/v1/auth/me/?optional=1").status_code == 204
    client.login()
    r = client.get("/api/v1/auth/me/?optional=1")
    assert r.status_code == 200 and r.json()["phone"]
