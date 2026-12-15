"""Security tests for the launch scope: guest isolation, private files, uploads, CSRF, SSRF, admin access, rate limits.

Each test names the attack it stops. Commerce-endpoint gating is in apps/accounts/tests/test_commerce_gate.py,
staff login in test_staff_login.py, client-IP spoofing in test_client_ip.py.
"""
from __future__ import annotations

import io
import re
import socket
import uuid

import pytest
from django.core import signing
from django.urls import URLPattern, URLResolver, get_resolver
from PIL import Image

from apps.accounts.models import User
from apps.designs.models import Design, DesignAsset
from common.storage import SIGNING_SALT, LocalPrivateStorage, StorageError, private_storage

pytestmark = pytest.mark.django_db


def _ids(resp):
    body = resp.json()
    items = body.get("results", body.get("items", [])) if isinstance(body, dict) else body
    return [x["id"] for x in items]


def _png(size, color=(10, 20, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    buf.seek(0)
    buf.name = "x.png"
    return buf


# --- 1. One guest can never touch another guest's work ---------------------------------------------------------------

def test_every_design_endpoint_is_isolated_between_guests(client, other_client, make_design):
    design = make_design()
    d = design["id"]
    other_client.csrf()
    attempts = {
        "get": other_client.get(f"/api/v1/designs/{d}/"),
        "put": other_client.put(f"/api/v1/designs/{d}/", {"document": design["document"], "base_revision": design["revision"]}),
        "duplicate": other_client.post(f"/api/v1/designs/{d}/duplicate/"),
        "versions": other_client.get(f"/api/v1/designs/{d}/versions/"),
        "restore": other_client.post(f"/api/v1/designs/{d}/versions/1/restore/"),
        "check": other_client.get(f"/api/v1/designs/{d}/check/"),
        "previews": other_client.get(f"/api/v1/designs/{d}/previews/"),
        "delete": other_client.delete(f"/api/v1/designs/{d}/"),
    }
    leaked = {k: r.status_code for k, r in attempts.items() if r.status_code not in (403, 404, 405)}
    assert not leaked, leaked
    assert d not in _ids(other_client.get("/api/v1/designs/"))
    # untouched
    assert client.get(f"/api/v1/designs/{d}/").json()["revision"] == design["revision"]


def test_photos_are_isolated_between_guests(client, other_client, jpeg):
    up = client.post("/api/v1/assets/", {"file": jpeg(), "rights_confirmed": "true"}, multipart=True).json()
    other_client.csrf()
    assert other_client.get(f"/api/v1/assets/{up['id']}/").status_code in (403, 404, 405)
    assert other_client.delete(f"/api/v1/assets/{up['id']}/").status_code in (403, 404)
    assert up["id"] not in _ids(other_client.get("/api/v1/assets/"))
    assert DesignAsset.objects.filter(public_id=up["id"]).exists()


def test_signed_in_customer_cannot_reach_a_guests_design(client, other_client, make_design):
    design = make_design(with_photo=False)
    other_client.login("9812300401")
    assert other_client.get(f"/api/v1/designs/{design['id']}/").status_code == 404


def test_forged_or_malformed_guest_cookie_gets_no_access(client, make_design):
    design = make_design(with_photo=False)
    from rest_framework.test import APIClient

    real = client.cookies["gid"].value
    one_char_off = real[:-1] + ("B" if real[-1] == "A" else "A")
    for value in ["x" * 40, one_char_off, "' OR 1=1 --" + "a" * 30]:
        c = APIClient()
        c.cookies["gid"] = value
        assert c.get(f"/api/v1/designs/{design['id']}/").status_code == 404, value


def test_client_cannot_take_ownership_through_the_payload(client, other_client, make_design):
    design = make_design(with_photo=False)
    victim = make_design(with_photo=False, c=other_client)
    doc = design["document"]
    r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": design["revision"],
                                                        "id": victim["id"], "user": 1, "guest_key": "x", "status": "ordered"})
    assert r.status_code in (200, 400)
    stored = Design.objects.get(public_id=design["id"])
    assert stored.user_id is None and stored.guest_key and stored.guest_key != "x"
    assert Design.objects.get(public_id=victim["id"]).revision == victim["revision"]


# --- 2. Private files: signed, expiring, unforgeable -----------------------------------------------------------------

def test_private_media_needs_a_valid_unexpired_signature(client, jpeg, settings):
    up = client.post("/api/v1/assets/", {"file": jpeg(), "rights_confirmed": "true"}, multipart=True).json()
    url = up["thumbUrl"]
    ok = client.get(url)
    assert ok.status_code == 200
    # Served as an inert image: no sniffing, no scripts, not indexed, not shared caches
    assert ok["Content-Type"].startswith("image/")
    assert ok["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in ok["Content-Security-Policy"]
    assert ok["Cache-Control"].startswith("private")
    token = url.rsplit("/", 1)[1]
    assert client.get(url[:-3] + ("AAA" if not url.endswith("AAA") else "BBB")).status_code == 404  # tampered
    # A token signed with another key (or salt) is refused
    forged = signing.dumps({"k": DesignAsset.objects.get(public_id=up["id"]).original_key}, salt="other-salt")
    assert client.get(f"/api/v1/media/{forged}").status_code == 404
    # Expired
    settings.SIGNED_URL_TTL_SECONDS = 1
    import time
    time.sleep(2.1)
    assert client.get(f"/api/v1/media/{token}").status_code == 404


def test_signed_key_cannot_escape_the_private_root():
    storage = private_storage()
    assert isinstance(storage, LocalPrivateStorage)
    for key in ["../../etc/passwd", "assets/../../../secret", "/etc/passwd"]:
        with pytest.raises(StorageError):
            storage.read(key)
    # even a validly signed traversal key is refused
    from django.test import Client

    token = signing.dumps({"k": "../../conftest.py"}, salt=SIGNING_SALT)
    assert Client().get(f"/api/v1/media/{token}").status_code == 404


def test_asset_responses_never_expose_storage_keys_or_paths(client, jpeg):
    up = client.post("/api/v1/assets/", {"file": jpeg(), "rights_confirmed": "true"}, multipart=True).json()
    body = str(up) + str(client.get(f"/api/v1/assets/{up['id']}/").json())
    asset = DesignAsset.objects.get(public_id=up["id"])
    for secret in (asset.original_key, asset.editor_key, str(private_storage().root) if hasattr(private_storage(), "root") else "/nope/"):
        assert secret not in body


# --- 3. Malicious uploads ------------------------------------------------------------------------------------------

def test_decompression_bomb_just_over_the_limit_is_refused(client, settings):
    # Pillow itself only refuses at 2x MAX_IMAGE_PIXELS; between 1x and 2x it decodes everything (memory DoS).
    settings.UPLOAD_MAX_PIXELS = 1_000_000
    r = client.post("/api/v1/assets/", {"file": _png((1300, 1000)), "rights_confirmed": "true"}, multipart=True)  # 1.3x
    assert r.status_code == 400 and r.json()["error"]["code"] in ("invalid_image", "image_too_large"), r.content
    r = client.post("/api/v1/assets/", {"file": _png((3000, 3000)), "rights_confirmed": "true"}, multipart=True)  # 9x
    assert r.status_code == 400


def test_lossless_formats_have_a_lower_pixel_cap(client, settings):
    settings.UPLOAD_MAX_PIXELS_LOSSLESS = 1_000_000
    r = client.post("/api/v1/assets/", {"file": _png((1300, 1000)), "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 400 and r.json()["error"]["code"] == "image_too_large"


def test_large_jpeg_keeps_full_size_metadata_and_small_editor_copy(client, jpeg):
    r = client.post("/api/v1/assets/", {"file": jpeg(6000, 4000), "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 201, r.content
    body = r.json()
    assert (body["width"], body["height"]) == (6000, 4000)
    assert max(body["editorWidth"], body["editorHeight"]) == 1600 and body["editorHeight"] == 1067


def test_rotated_phone_photo_reports_its_displayed_size(client):
    from common.sample_images import landscape

    img = landscape(4000, 3000, 2)
    exif = img.getexif()
    exif[0x0112] = 6  # stored landscape, shown portrait (phone held upright)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, exif=exif.tobytes())
    buf.seek(0)
    buf.name = "upright.jpg"
    body = client.post("/api/v1/assets/", {"file": buf, "rights_confirmed": "true"}, multipart=True).json()
    assert (body["width"], body["height"]) == (3000, 4000)
    assert (body["editorWidth"], body["editorHeight"]) == (1200, 1600)


def test_oversized_file_is_refused(client, settings, jpeg):
    settings.UPLOAD_MAX_BYTES = 50_000
    r = client.post("/api/v1/assets/", {"file": jpeg(2400, 1800), "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 400 and r.json()["error"]["code"] == "file_too_large"


@pytest.mark.parametrize("payload,name", [
    (b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(1)</script></svg>', "photo.jpg"),
    (b"<html><script>alert(document.cookie)</script></html>", "photo.png"),
    (b"MZ\x90\x00" + b"\x00" * 2000, "photo.jpg"),
    (b"GIF89a/*" + b"\x00" * 50 + b"*/=alert(1);", "photo.gif"),
])
def test_non_photo_payloads_are_refused(client, payload, name):
    f = io.BytesIO(payload)
    f.name = name
    r = client.post("/api/v1/assets/", {"file": f, "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_image"


def test_polyglot_photo_is_stored_under_a_server_chosen_name_and_served_inert(client, jpeg):
    data = jpeg().getvalue() + b"<script>alert(1)</script><?php system($_GET['c']); ?>"
    f = io.BytesIO(data)
    f.name = "../../../evil.php"
    r = client.post("/api/v1/assets/", {"file": f, "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 201, r.content
    asset = DesignAsset.objects.get(public_id=r.json()["id"])
    assert ".." not in asset.original_key and not asset.original_key.endswith(".php")
    assert asset.original_key.endswith("original.jpg")
    served = client.get(r.json()["editorUrl"])
    assert served["Content-Type"] == "image/jpeg" and b"<script>" not in served.content  # editor copy is re-encoded


# --- 4. CSRF on every state-changing launch endpoint ---------------------------------------------------------------

def test_state_changes_without_csrf_token_are_refused(client, make_design, jpeg):
    design = make_design(with_photo=False)
    from rest_framework.test import APIClient

    raw = APIClient(enforce_csrf_checks=True)
    raw.cookies = client.cookies  # same victim cookies, but the attacker's page can't read the CSRF token
    d = design["id"]
    checks = [
        raw.put(f"/api/v1/designs/{d}/", {"document": design["document"], "base_revision": design["revision"]}, format="json"),
        raw.delete(f"/api/v1/designs/{d}/"),
        raw.post("/api/v1/designs/", {}, format="json"),
        raw.post("/api/v1/assets/", {"file": jpeg(), "rights_confirmed": "true"}, format="multipart"),
        raw.post("/api/v1/auth/staff/login/", {"phone": "9812300999", "password": "x", "code": "000000"}, format="json"),
        raw.post("/api/v1/contact/", {"name": "a", "email": "a@example.com", "message": "hi"}, format="json"),
    ]
    assert [r.status_code for r in checks] == [403] * len(checks)
    assert Design.objects.filter(public_id=d).exists()


# --- 5. No server-side request forgery -----------------------------------------------------------------------------

@pytest.fixture
def no_network(monkeypatch):
    calls = []

    def refuse(self, address, *a, **kw):
        calls.append(address)
        raise OSError("network disabled in this test")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    return calls


def test_svg_import_never_fetches_external_urls(client, no_network):
    User.objects.create(phone="+919812300402", is_staff=True, staff_role="content_manager")
    client.login("9812300402")
    svg = b"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 100">
      <image href="http://169.254.169.254/latest/meta-data/" x="0" y="0" width="50" height="50"/>
      <image xlink:href="file:///etc/passwd" x="50" y="0" width="50" height="50"/>
      <use href="http://127.0.0.1:6379/#x"/>
      <rect x="10" y="60" width="30" height="30" fill="url(http://evil.example/p.svg#g)"/>
      <rect x="60" y="60" width="30" height="30" fill="#112233"/>
    </svg>"""
    f = io.BytesIO(svg)
    f.name = "art.svg"
    r = client.post("/api/v1/admin/studio/import/", {"file": f}, multipart=True)
    assert r.status_code in (201, 400), r.content
    assert no_network == []
    if r.status_code == 201:
        assert not any(e.get("type") == "image" for e in r.json()["document"]["pages"][0]["elements"])


def test_design_documents_cannot_point_the_renderer_at_urls(client, make_design, no_network):
    design = make_design(with_photo=False)
    doc = design["document"]
    img = next(e for e in doc["pages"][0]["elements"] if e["type"] == "image")
    for bad in ("http://169.254.169.254/latest/meta-data/", "file:///etc/passwd", str(uuid.uuid4())):
        img["assetId"] = bad
        r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": design["revision"]})
        assert r.status_code == 400, (bad, r.content)
    assert no_network == []


# --- 6. Staff-only surfaces ----------------------------------------------------------------------------------------

def _admin_paths():
    from config import admin_api_urls

    def walk(patterns, prefix=""):
        for p in patterns:
            route = str(p.pattern)
            if isinstance(p, URLResolver):
                yield from walk(p.url_patterns, prefix + route)
            elif isinstance(p, URLPattern):
                yield prefix + route

    out = set()
    for route in walk(admin_api_urls.urlpatterns):
        path = route.lstrip("^").rstrip("$").replace("\\Z", "").replace("\\.", ".")
        path = re.sub(r"\(\?P<[^>]+>[^)]*\)", "1", path)  # router regex groups
        path = re.sub(r"<uuid:[^>]+>", str(uuid.uuid4()), path)
        path = re.sub(r"<[^>]+>", "1", path)  # int/slug/str converters
        out.add("/api/v1/admin/" + path)
    return sorted(out)


ADMIN_PATHS = _admin_paths()


def test_admin_route_list_is_not_empty():
    assert len(ADMIN_PATHS) > 20, ADMIN_PATHS


@pytest.mark.parametrize("who", ["guest", "customer"])
def test_no_admin_endpoint_answers_guests_or_customers(client, who):
    if who == "customer":
        client.login("9812300403")
    else:
        client.csrf()
    open_ = {}
    for path in ADMIN_PATHS:
        for method in ("get", "post"):
            r = getattr(client, method)(path) if method == "get" else client.post(path, {})
            if r.status_code not in (401, 403):
                open_[f"{method.upper()} {path}"] = r.status_code
    assert not open_, open_
    assert get_resolver() is not None


def test_django_admin_is_not_served():
    from django.test import Client

    assert Client().get("/django-admin/").status_code == 404


# --- 7. Rate limits that protect the launch endpoints ---------------------------------------------------------------

def test_photo_uploads_are_rate_limited(client, monkeypatch, image_bytes):
    from common.throttling import ScopedRateThrottle

    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {**ScopedRateThrottle.THROTTLE_RATES, "uploads": "2/min"})
    codes = [client.post("/api/v1/assets/", {"file": image_bytes("PNG", (100, 80)), "rights_confirmed": "true"}, multipart=True).status_code
             for _ in range(4)]
    assert codes[:2] == [400, 400] and codes[2:] == [429, 429], codes  # small images are rejected, but still counted
