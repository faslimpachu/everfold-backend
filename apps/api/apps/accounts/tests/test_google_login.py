"""Customer sign-in with Google: real RS256 tokens, signed by a throwaway key that stands in for Google's."""
import datetime
import time

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from google.auth import crypt, jwt
from google.auth import exceptions as google_exceptions
from google.oauth2 import id_token

from apps.accounts.models import AuthSession, User

CLIENT_ID = "123-test.apps.googleusercontent.com"
URL = "/api/v1/auth/google/"


def _key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
            .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=1)).sign(key, hashes.SHA256()))
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()).decode()
    return crypt.RSASigner.from_string(pem, "k1"), cert.public_bytes(serialization.Encoding.PEM).decode()


GOOGLE, GOOGLE_CERT = _key()
STRANGER, _ = _key()


@pytest.fixture(autouse=True)
def google(settings, monkeypatch, db):
    settings.GOOGLE_CLIENT_ID = CLIENT_ID
    settings.GOOGLE_LOGIN_ENABLED = True
    settings.CUSTOMER_LOGIN_METHODS = ["google"]
    monkeypatch.setattr(id_token, "_fetch_certs", lambda request, url: {"k1": GOOGLE_CERT})


def token(signer=GOOGLE, **over):
    now = int(time.time())
    claims = {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "g-1", "email": "Asha@Example.com", "email_verified": True,
              "name": "Asha Nair", "iat": now, "exp": now + 3600, **over}
    return jwt.encode(signer, claims).decode()


def test_creates_account_session_and_is_repeatable(client, other_client):
    r = client.post(URL, {"credential": token()})
    assert r.status_code == 200, r.content
    me = r.json()["user"]
    assert (me["email"], me["full_name"], me["phone"], me["is_staff"]) == ("asha@example.com", "Asha Nair", None, False)
    assert client.get("/api/v1/auth/me/").status_code == 200
    again = other_client.post(URL, {"credential": token(email="new@example.com")}).json()["user"]
    assert again["public_id"] == me["public_id"]  # same Google account, even after its email changed
    other_client.post(URL, {"credential": token(sub="g-2", email="b@example.com")})
    assert User.objects.filter(google_sub__isnull=False, phone__isnull=True).count() == 2  # several accounts without a phone


@pytest.mark.parametrize("bad", [
    lambda: token(signer=STRANGER),
    lambda: token(aud="someone-else.apps.googleusercontent.com"),
    lambda: token(iss="https://evil.example"),
    lambda: token(iat=int(time.time()) - 7200, exp=int(time.time()) - 3600),
    lambda: "not-a-token",
    lambda: token()[:-6] + "AAAAAA",
])
def test_rejects_untrusted_tokens(client, bad):
    r = client.post(URL, {"credential": bad()})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "google_token_invalid"
    assert not User.objects.filter(google_sub__isnull=False).exists()


@pytest.mark.parametrize("value", [False, "false", None])
def test_needs_verified_email(client, value):
    r = client.post(URL, {"credential": token(email_verified=value)})
    assert r.json()["error"]["code"] == "google_email_unverified"


def test_never_takes_over_an_account_by_email(client):
    staff = User.objects.create_user("+919812300099", is_staff=True, staff_role="super_admin", email="asha@example.com")
    me = client.post(URL, {"credential": token()}).json()["user"]
    assert me["public_id"] != str(staff.public_id)
    assert me["permissions"] == []
    assert client.get("/api/v1/admin/products/").status_code == 403


def test_linked_staff_account_gets_no_admin_session(client):
    User.objects.create_user("+919812300098", is_staff=True, staff_role="super_admin", google_sub="g-1")
    me = client.post(URL, {"credential": token()}).json()["user"]
    assert me["permissions"] == []
    assert AuthSession.objects.latest("id").is_staff_session is False


def test_disabled_account_and_google_outage(client, monkeypatch):
    client.post(URL, {"credential": token()})
    User.objects.filter(google_sub="g-1").update(is_active=False)
    assert client.post(URL, {"credential": token()}).json()["error"]["code"] == "account_disabled"

    def down(request, url):
        raise google_exceptions.TransportError("down")

    monkeypatch.setattr(id_token, "_fetch_certs", down)
    assert client.post(URL, {"credential": token()}).status_code == 503


def test_guest_design_moves_into_account(client):
    from apps.designs.models import Design
    from apps.catalog.models import Product

    variant = Product.objects.get(slug="family-desk-calendar").variants.filter(is_active=True, format_code="A5_LANDSCAPE").first()
    template = client.get(f"/api/v1/templates/?product=family-desk-calendar&variant={variant.pk}").json()[0]
    r = client.post("/api/v1/designs/", {"variant_id": variant.pk, "template_slug": template["slug"]})
    assert r.status_code == 201, r.content
    client.post(URL, {"credential": token()})
    design = Design.objects.latest("id")
    assert design.user.google_sub == "g-1"


def test_phone_codes_closed_and_site_lists_methods(client, settings):
    for path in ("request", "verify"):
        r = client.post(f"/api/v1/auth/otp/{path}/", {"phone": "9876543210", "code": "123456"})
        assert (r.status_code, r.json()["error"]["code"]) == (404, "login_method_unavailable")
    site = client.get("/api/v1/site/").json()
    assert (site["login_methods"], site["google_client_id"]) == (["google"], CLIENT_ID)
    settings.GOOGLE_LOGIN_ENABLED = False
    assert client.get("/api/v1/site/").json()["login_methods"] == []
    assert client.post(URL, {"credential": token()}).status_code == 404


def test_works_while_ordering_is_off(client, settings):
    settings.COMMERCE_ENABLED = False
    assert client.post(URL, {"credential": token()}).status_code == 200


def test_csrf_is_required(client):
    from rest_framework.test import APIClient

    r = APIClient(enforce_csrf_checks=True).post(URL, {"credential": token()}, format="json")
    assert r.status_code == 403
