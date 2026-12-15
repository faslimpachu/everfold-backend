from __future__ import annotations

import io

import pytest
from django.core.management import call_command
from PIL import Image
from rest_framework.test import APIClient

from common.sample_images import landscape


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        call_command("seed_dev", "--skip-images", verbosity=0)


class Client(APIClient):
    """API client that behaves like the browser: cookies + CSRF header on unsafe requests."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("enforce_csrf_checks", True)
        super().__init__(*args, **kwargs)

    def csrf(self):
        self.get("/api/v1/auth/csrf/")
        return self.cookies["csrftoken"].value

    def _unsafe(self, method, path, data=None, **kwargs):
        token = self.cookies["csrftoken"].value if "csrftoken" in self.cookies else self.csrf()
        kwargs.setdefault("format", "json" if not kwargs.get("multipart") else None)
        kwargs.pop("multipart", None)
        if kwargs.get("format") is None:
            kwargs.pop("format")
        return getattr(super(), method)(path, data, HTTP_X_CSRFTOKEN=token, **kwargs)

    def post(self, path, data=None, **kwargs):
        return self._unsafe("post", path, data, **kwargs)

    def put(self, path, data=None, **kwargs):
        return self._unsafe("put", path, data, **kwargs)

    def patch(self, path, data=None, **kwargs):
        return self._unsafe("patch", path, data, **kwargs)

    def delete(self, path, data=None, **kwargs):
        return self._unsafe("delete", path, data, **kwargs)

    def login(self, phone="9876543210"):
        from apps.accounts.models import User

        if User.objects.filter(phone=f"+91{phone[-10:]}", is_staff=True).exists():
            return self.staff_login(phone)
        r = self.post("/api/v1/auth/otp/request/", {"phone": phone})
        assert r.status_code == 200, r.content
        r = self.post("/api/v1/auth/otp/verify/", {"phone": phone, "code": "123456"})
        assert r.status_code == 200, r.content
        return r.json()["user"]

    def staff_login(self, phone):
        """The admin sign-in: WhatsApp code (test code), as staff use it."""
        r = self.post("/api/v1/auth/staff/otp/request/", {"phone": phone})
        assert r.status_code == 200, r.content
        r = self.post("/api/v1/auth/staff/otp/verify/", {"phone": phone, "code": "123456"})
        assert r.status_code == 200, r.content
        return r.json()["user"]


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def other_client():
    return Client()


def make_jpeg(width=2400, height=1800, seed=1) -> io.BytesIO:
    buf = io.BytesIO()
    landscape(width, height, seed).save(buf, "JPEG", quality=85)
    buf.seek(0)
    buf.name = f"photo-{seed}.jpg"
    return buf


@pytest.fixture
def jpeg():
    return make_jpeg


@pytest.fixture
def make_design(client):
    """Create a design from a seed template (as the client's current identity) with one uploaded photo."""

    def _make(product_slug="desk-calendar", with_photo=True, photo_size=(2400, 1800), c=None):
        c = c or client
        product = c.get(f"/api/v1/catalog/products/{product_slug}/").json()
        variant = product["variants"][0]
        templates = c.get(f"/api/v1/templates/?product={product_slug}&variant={variant['id']}").json()
        r = c.post("/api/v1/designs/", {"variant_id": variant["id"], "template_slug": templates[0]["slug"]})
        assert r.status_code == 201, r.content
        design = r.json()
        if with_photo:
            up = c.post("/api/v1/assets/", {"file": make_jpeg(*photo_size), "rights_confirmed": "true"}, multipart=True)
            assert up.status_code == 201, up.content
            asset_id = up.json()["id"]
            doc = design["document"]
            for page in doc["pages"]:
                for el in page["elements"]:
                    if el["type"] == "image":
                        el["assetId"] = asset_id
            r = c.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": design["revision"]})
            assert r.status_code == 200, r.content
            design = c.get(f"/api/v1/designs/{design['id']}/").json()
        return design

    return _make


@pytest.fixture
def image_bytes():
    def _make(fmt="PNG", size=(800, 600)):
        buf = io.BytesIO()
        Image.new("RGB", size, (200, 100, 50)).save(buf, fmt)
        buf.seek(0)
        buf.name = f"x.{fmt.lower()}"
        return buf

    return _make
