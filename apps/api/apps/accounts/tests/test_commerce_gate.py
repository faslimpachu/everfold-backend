"""Launch scope: with COMMERCE_ENABLED off, ordering/payment/OTP endpoints are closed; design features stay open."""
import pytest
from rest_framework.test import APIClient

CLOSED = [
    ("post", "/api/v1/auth/otp/request/"),
    ("post", "/api/v1/auth/otp/verify/"),
    ("get", "/api/v1/cart/"),
    ("post", "/api/v1/cart/items/"),
    ("post", "/api/v1/checkout/"),
    ("get", "/api/v1/orders/"),
    ("post", "/api/v1/payments/verify/"),
    ("post", "/api/v1/payments/webhooks/razorpay/"),
    ("post", "/api/v1/payments/mock/complete/"),
    ("post", "/api/v1/track/lookup/"),
]
OPEN = ["/api/v1/health/", "/api/v1/templates/", "/api/v1/catalog/products/", "/api/v1/catalog/categories/", "/api/v1/designs/", "/api/v1/studio/assets/"]


@pytest.fixture
def commerce_off(settings):
    settings.COMMERCE_ENABLED = False


@pytest.mark.django_db
@pytest.mark.parametrize("method,url", CLOSED)
def test_commerce_endpoints_closed(commerce_off, method, url):
    r = getattr(APIClient(), method)(url, {}, format="json")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_available"


@pytest.mark.django_db
@pytest.mark.parametrize("url", OPEN)
def test_design_endpoints_stay_open(commerce_off, url):
    assert APIClient().get(url).status_code == 200


@pytest.mark.django_db
def test_staff_login_route_not_gated(commerce_off):
    r = APIClient().post("/api/v1/auth/staff/login/", {}, format="json")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "staff_login_failed"


@pytest.mark.django_db
def test_notifications_skipped_when_commerce_off(commerce_off):
    from apps.notifications.models import Notification
    from apps.notifications.services import send_notification

    n = Notification.objects.create(channel="whatsapp", recipient="+919812300015", template_code=Notification._meta.get_field("template_code").choices[0][0])
    send_notification(n)
    n.refresh_from_db()
    assert n.status == "skipped"


@pytest.mark.django_db
def test_admin_api_has_no_public_index():
    assert APIClient().get("/api/v1/admin/").status_code == 404
    assert APIClient().get("/api/v1/admin/products/").status_code in (401, 403)


def test_render_task_routed_to_pdf_queue(settings):
    assert settings.CELERY_TASK_ROUTES["apps.fulfillment.tasks.render_print_job"]["queue"] == "pdf"
    assert settings.CELERY_TASK_REJECT_ON_WORKER_LOST is True


@pytest.mark.django_db
def test_render_task_skips_job_already_rendering(monkeypatch):
    from types import SimpleNamespace

    from django.utils import timezone

    from apps.fulfillment import tasks

    fake = SimpleNamespace(status="rendering", updated_at=timezone.now())

    class Q:
        def select_related(self, *a):
            return self

        def filter(self, **kw):
            return self

        def first(self):
            return fake

    monkeypatch.setattr(tasks.PrintJob, "objects", Q())
    monkeypatch.setattr(tasks, "render_job", lambda job: (_ for _ in ()).throw(AssertionError("rendered twice")))
    assert tasks.render_print_job.run(1) == "duplicate"
