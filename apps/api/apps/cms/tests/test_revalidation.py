"""Admin → storefront sync: content changes trigger an authenticated storefront revalidation."""
from unittest import mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.catalog.models import ProductCategory
from apps.cms.models import SiteSettings
from apps.conftest import make_jpeg

pytestmark = pytest.mark.django_db

URL = "http://storefront.test/api/revalidate"


@pytest.fixture
def storefront(settings):
    settings.STOREFRONT_REVALIDATE_URL = URL
    settings.STOREFRONT_REVALIDATE_SECRET = "s" * 32
    with mock.patch("apps.cms.tasks.requests.post") as post:
        post.return_value.raise_for_status.return_value = None
        yield post


def test_content_change_posts_revalidation_after_commit(storefront, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        s = SiteSettings.load()
        s.announcement = "Changed"
        s.save()
    storefront.assert_called_once()
    args, kwargs = storefront.call_args
    assert args[0] == URL
    assert kwargs["json"] == {"tags": ["content"]}
    assert kwargs["headers"]["x-revalidate-secret"] == "s" * 32


def test_rolled_back_change_does_not_revalidate(storefront, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        ProductCategory.objects.filter(slug="wall-calendars").update(description="x")  # .update() sends no signal
    assert callbacks == []
    storefront.assert_not_called()


def test_storefront_down_never_breaks_the_save(settings, django_capture_on_commit_callbacks):
    import requests

    settings.STOREFRONT_REVALIDATE_URL = URL
    with mock.patch("apps.cms.tasks.requests.post", side_effect=requests.ConnectionError("down")):
        with django_capture_on_commit_callbacks(execute=True):
            cat = ProductCategory.objects.get(slug="wall-calendars")
            cat.description = "Still saved"
            cat.save()
    assert ProductCategory.objects.get(slug="wall-calendars").description == "Still saved"


def test_no_url_configured_means_no_calls(settings, django_capture_on_commit_callbacks):
    settings.STOREFRONT_REVALIDATE_URL = ""
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        SiteSettings.load().save()
    assert callbacks == []


def test_admin_can_upload_replace_and_remove_category_image(client):
    client.login("9999999999")
    cat = ProductCategory.objects.get(slug="family-desk-calendars")
    upload = SimpleUploadedFile("wall.jpg", make_jpeg(800, 500).read(), content_type="image/jpeg")
    r = client.patch(f"/api/v1/admin/categories/{cat.pk}/", {"image": upload}, multipart=True)
    assert r.status_code == 200, r.content
    cat.refresh_from_db()
    assert cat.image.name.startswith("categories/")
    public = client.get("/api/v1/catalog/categories/family-desk-calendars/").json()
    assert public["image_url"] and "/media/categories/" in public["image_url"]

    r = client.patch(f"/api/v1/admin/categories/{cat.pk}/", {"image__clear": "1"})
    assert r.status_code == 200, r.content
    cat.refresh_from_db()
    assert not cat.image
    assert client.get("/api/v1/catalog/categories/family-desk-calendars/").json()["image_url"] is None


def test_public_media_is_served_with_cache_headers(client, settings):
    # The /media/ route is bound to MEDIA_ROOT at import time: write into the real (test) media root.
    from pathlib import Path

    folder = Path(settings.MEDIA_ROOT) / "e2e-test"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "x.jpg").write_bytes(make_jpeg(400, 300).read())
    r = client.get("/media/e2e-test/x.jpg")
    assert r.status_code == 200
    assert "max-age" in r["Cache-Control"] and "public" in r["Cache-Control"]
    assert client.get("/media/../config/settings.py").status_code in (400, 404)


def test_second_revalidation_is_scheduled_for_in_flight_renders(storefront, settings, django_capture_on_commit_callbacks):
    settings.STOREFRONT_REVALIDATE_SETTLE_SECONDS = 3
    with mock.patch("apps.cms.revalidation.threading.Timer") as timer:
        with django_capture_on_commit_callbacks(execute=True):
            s = SiteSettings.load()
            s.announcement = "Changed again"
            s.save()
    storefront.assert_called_once()  # immediate invalidation
    timer.assert_called_once()
    delay, fn = timer.call_args.args[:2]
    assert delay == 3 and timer.call_args.kwargs["args"] == [["content"]]
    timer.return_value.start.assert_called_once()
