"""A verified payment is never lost and never counted twice, whatever order the signals arrive in."""
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.notifications.models import Notification
from apps.orders.models import Order, OrderStatus
from apps.orders.tests.test_checkout_flow import _webhook, place_order
from apps.payments import services
from apps.payments.models import Payment, PaymentEvent
from apps.payments.tasks import reconcile_pending_payments

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _mock_gateway_everywhere(monkeypatch):
    """Webhooks name the "razorpay" provider; in tests every provider is the local simulator."""
    from apps.payments.gateways import MockGateway

    monkeypatch.setattr(services, "get_gateway", lambda name=None: MockGateway())


def _simulate(client, payment):
    return client.post("/api/v1/payments/mock/complete/", {"provider_order_id": payment["provider_order_id"], "outcome": "success"}).json()


def _captured_payload(sim, amount=65900):
    return {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": sim["provider_payment_id"], "order_id": sim["provider_order_id"], "amount": amount, "currency": "INR", "status": "captured",
        "method": "upi"}}}}


def _assert_paid_once(order_number):
    order = Order.objects.get(number=order_number)
    assert order.payment_status == "paid" and order.status == OrderStatus.DESIGN_VALIDATION
    assert order.payments.filter(status="captured").count() == 1
    assert Notification.objects.filter(order=order, template_code="order_confirmation", channel="whatsapp").count() == 1  # default: WhatsApp only
    assert order.history.filter(to_status=OrderStatus.PAYMENT_CONFIRMED).count() == 1
    return order


def test_webhook_before_browser_callback_then_refresh(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    sim = _simulate(client, result["payment"])
    raw = client.__class__(enforce_csrf_checks=False)
    with django_capture_on_commit_callbacks(execute=True):
        assert _webhook(raw, _captured_payload(sim), "evt_early").status_code == 200
    verify = {"provider_order_id": sim["provider_order_id"], "provider_payment_id": sim["provider_payment_id"], "signature": sim["signature"]}
    for _ in range(3):  # late browser callback, then the customer refreshes the success page twice
        with django_capture_on_commit_callbacks(execute=True):
            r = client.post("/api/v1/payments/verify/", verify)
        assert r.status_code == 200 and r.json()["paid"] is True
    _assert_paid_once(result["order_number"])


def test_browser_closed_after_paying_is_recovered_by_reconciliation(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    _simulate(client, result["payment"])  # paid at the gateway; no callback, no webhook
    assert Order.objects.get(number=result["order_number"]).payment_status == "pending"
    Payment.objects.filter(provider_order_id=result["payment"]["provider_order_id"]).update(created_at=timezone.now() - timedelta(minutes=20))
    with django_capture_on_commit_callbacks(execute=True):
        reconcile_pending_payments()
        reconcile_pending_payments()
    _assert_paid_once(result["order_number"])


def test_webhook_that_failed_mid_processing_is_retried(client, make_design, django_capture_on_commit_callbacks, monkeypatch):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    sim = _simulate(client, result["payment"])
    raw = client.__class__(enforce_csrf_checks=False)
    real = services.mark_captured

    def boom(*a, **k):
        raise RuntimeError("database hiccup")

    monkeypatch.setattr(services, "mark_captured", boom)
    assert _webhook(raw, _captured_payload(sim), "evt_retry").status_code == 500  # provider will retry
    assert Order.objects.get(number=result["order_number"]).payment_status == "pending"
    monkeypatch.setattr(services, "mark_captured", real)
    with django_capture_on_commit_callbacks(execute=True):
        assert _webhook(raw, _captured_payload(sim), "evt_retry").status_code == 200
    assert PaymentEvent.objects.get(event_id="wh:evt_retry").processed_at is not None
    _assert_paid_once(result["order_number"])


def test_frontend_cannot_mark_paid_without_a_real_gateway_payment(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    # a forged callback with a made-up payment id: the signature fails, so nothing changes
    r = client.post("/api/v1/payments/verify/", {"provider_order_id": result["payment"]["provider_order_id"], "provider_payment_id": "pay_fake",
                                                 "signature": "a" * 64})
    assert r.status_code == 400
    order = Order.objects.get(number=result["order_number"])
    assert order.payment_status == "pending" and order.status == OrderStatus.PENDING_PAYMENT


def test_paid_order_keeps_its_design_when_the_template_changes(client, make_design, django_capture_on_commit_callbacks):
    from apps.orders.tests.test_checkout_flow import pay

    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    assert pay(client, result["payment"], django_capture_on_commit_callbacks).json()["paid"] is True
    order = Order.objects.get(number=result["order_number"])
    item = order.items.get()
    snapshot = item.design_version.document
    # the customer keeps editing their design, and the admin edits the template it came from
    design = item.design
    design.document = {**design.document, "meta": {**design.document["meta"], "title": "Changed later"}}
    design.save()
    item.refresh_from_db()
    assert item.design_version.document == snapshot
