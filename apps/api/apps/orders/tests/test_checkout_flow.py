"""End-to-end backend journey: design → cart → OTP → checkout → payment → notifications → print PDF → fulfilment."""
import hashlib
import hmac
import json
import uuid
from decimal import Decimal

import pytest
from django.conf import settings
from django.test import override_settings

from apps.accounts.models import User
from apps.fulfillment.models import PrintJob
from apps.notifications.models import Notification, OutboxEvent
from apps.orders.models import Order, OrderStatus
from apps.orders.state_machine import transition
from apps.payments.models import Payment, PaymentEvent
from common.exceptions import DomainError
from common.storage import private_storage

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _email_and_whatsapp(settings):
    """These tests cover the two-channel setup (NOTIFICATION_CHANNELS=whatsapp,email)."""
    settings.NOTIFICATION_CHANNELS = ["whatsapp", "email"]
    settings.WHATSAPP_UPDATES_REQUIRED = False

ADDRESS = {"full_name": "Asha Nair", "phone": "9876543210", "line1": "12 MG Road", "city": "Kochi", "state": "Kerala", "pincode": "682001"}


def checkout_body(**overrides):
    body = {"idempotency_key": uuid.uuid4().hex, "customer_name": "Asha Nair", "email": "asha@example.com", "phone": "9876543210",
            "address": ADDRESS, "whatsapp_opt_in": True, "accept_terms": True, "accept_rights": True}
    body.update(overrides)
    return body


def place_order(client, make_design, django_capture_on_commit_callbacks, qty=1):
    design = make_design()
    r = client.post("/api/v1/cart/items/", {"design_id": design["id"], "quantity": qty})
    assert r.status_code == 201, r.content
    assert client.post("/api/v1/checkout/", checkout_body()).status_code in (401, 403)  # login required at checkout only
    client.login("9876543210")
    cart = client.get("/api/v1/cart/").json()
    assert len(cart["items"]) == 1  # guest cart survived login
    body = checkout_body()
    with django_capture_on_commit_callbacks(execute=True):
        r = client.post("/api/v1/checkout/", body)
    assert r.status_code == 201, r.content
    return r.json(), body


def pay(client, payment, django_capture_on_commit_callbacks, outcome="success"):
    sim = client.post("/api/v1/payments/mock/complete/", {"provider_order_id": payment["provider_order_id"], "outcome": outcome}).json()
    if outcome != "success":
        return client.post("/api/v1/payments/failure/", {"provider_order_id": payment["provider_order_id"],
                                                          "provider_payment_id": sim["provider_payment_id"], "reason": "declined"})
    with django_capture_on_commit_callbacks(execute=True):
        return client.post("/api/v1/payments/verify/", {"provider_order_id": sim["provider_order_id"], "provider_payment_id": sim["provider_payment_id"],
                                                         "signature": sim["signature"]})


def test_full_purchase_flow(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    order = Order.objects.get(number=result["order_number"])
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert order.total == Decimal("659.00")  # 599 desk calendar + 60 flat shipping, computed server-side
    assert result["payment"]["amount"] == 65900
    assert order.items.get().design_version.reason == "order"

    r = pay(client, result["payment"], django_capture_on_commit_callbacks)
    assert r.status_code == 200, r.content
    assert r.json()["paid"] is True
    order.refresh_from_db()
    assert order.payment_status == "paid"
    assert order.status == OrderStatus.DESIGN_VALIDATION
    payment = order.payments.get()
    assert payment.signature_verified and payment.provider_payment_id.startswith("pay_mock")
    assert client.get("/api/v1/cart/").json()["items"] == []

    # Notifications: independent email + WhatsApp (opted in)
    channels = set(Notification.objects.filter(order=order, template_code="order_confirmation").values_list("channel", flat=True))
    assert channels == {"email", "whatsapp"}
    assert set(Notification.objects.filter(order=order).values_list("status", flat=True)) == {"sent"}
    assert not OutboxEvent.objects.filter(status="pending").exists()

    # Production: preflight + PDF generated automatically
    job = PrintJob.objects.get(order=order)
    assert job.status == "rendered", job.preflight_report or job.last_error
    pdf = private_storage().read(job.pdf_key)
    assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page") >= 13
    assert b"/TrimBox" in pdf and b"/BleedBox" in pdf

    # Customer views
    detail = client.get(f"/api/v1/orders/{order.number}/").json()
    assert detail["payment"]["payment_id"] == payment.provider_payment_id
    tracking = client.get(f"/api/v1/track/{order.tracking_token}/").json()
    assert tracking["number"] == order.number and "address" not in tracking
    assert client.get(f"/api/v1/orders/{order.number}/invoice/").status_code == 200


def test_admin_fulfilment_workflow(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    pay(client, result["payment"], django_capture_on_commit_callbacks)
    number = result["order_number"]

    admin = client.__class__()
    admin.login("9999999999")
    detail = admin.get(f"/api/v1/admin/orders/{number}/").json()
    job_id = detail["print_jobs"][0]["id"]
    assert detail["print_jobs"][0]["status"] == "rendered"
    assert admin.get(f"/api/v1/admin/print-jobs/{job_id}/file/").json()["url"]
    assert admin.post(f"/api/v1/admin/print-jobs/{job_id}/approve/").json()["status"] == "ready_for_printing"
    for status in ("sent", "printing", "printed"):
        r = admin.patch(f"/api/v1/admin/print-jobs/{job_id}/update/", {"status": status})
        assert r.status_code == 200, r.content
    assert r.json()["status"] == "quality_check"
    r = admin.patch(f"/api/v1/admin/print-jobs/{job_id}/update/", {"qc_status": "passed", "packaging_status": "packed"})
    assert r.json()["status"] == "packed"
    with django_capture_on_commit_callbacks(execute=True):
        r = admin.post(f"/api/v1/admin/orders/{number}/shipments/", {"courier_name": "Test Courier", "tracking_number": "AWB123", "dispatch": True})
    assert r.json()["status"] == "dispatched"
    assert Notification.objects.filter(order__number=number, template_code="order_dispatched", channel="email").exists()
    shipment_id = r.json()["shipments"][0]["id"]
    r = admin.patch(f"/api/v1/admin/shipments/{shipment_id}/", {"status": "delivered"})
    assert r.json()["status"] == "delivered"
    assert [h["to"] for h in r.json()["history"]][-3:] == ["packed", "dispatched", "delivered"]


def test_failed_payment_then_retry(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    pay(client, result["payment"], django_capture_on_commit_callbacks, outcome="failure")
    order = Order.objects.get(number=result["order_number"])
    assert order.payment_status == "failed" and order.status == OrderStatus.PENDING_PAYMENT
    retry = client.post(f"/api/v1/orders/{order.number}/pay/").json()
    assert retry["payment"]["provider_order_id"] != result["payment"]["provider_order_id"]
    assert retry["payment"]["amount"] == 65900
    assert pay(client, retry["payment"], django_capture_on_commit_callbacks).json()["paid"] is True


def test_duplicate_checkout_is_idempotent(client, make_design, django_capture_on_commit_callbacks):
    result, body = place_order(client, make_design, django_capture_on_commit_callbacks)
    again = client.post("/api/v1/checkout/", body)
    assert again.status_code == 200 and again.json()["order_number"] == result["order_number"]
    same_cart_new_key = client.post("/api/v1/checkout/", checkout_body())
    assert same_cart_new_key.json()["order_number"] == result["order_number"]
    assert Order.objects.filter(user__phone="+919876543210").count() == 1


def test_invalid_signature_never_marks_paid(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    sim = client.post("/api/v1/payments/mock/complete/", {"provider_order_id": result["payment"]["provider_order_id"], "outcome": "success"}).json()
    r = client.post("/api/v1/payments/verify/", {"provider_order_id": sim["provider_order_id"], "provider_payment_id": sim["provider_payment_id"],
                                                 "signature": "0" * 64})
    assert r.status_code == 400
    assert Order.objects.get(number=result["order_number"]).payment_status == "pending"


def _webhook(client, payload: dict, event_id: str, secret: str | None = None):
    body = json.dumps(payload).encode()
    sig = hmac.new((secret or settings.MOCK_PAYMENT_SECRET + ":webhook").encode(), body, hashlib.sha256).hexdigest()
    return client.generic("POST", "/api/v1/payments/webhooks/razorpay/", body, content_type="application/json",
                          HTTP_X_RAZORPAY_SIGNATURE=sig, HTTP_X_RAZORPAY_EVENT_ID=event_id)


@override_settings(PAYMENT_PROVIDER="mock")
def test_webhook_marks_paid_once_and_rejects_bad_signatures(client, make_design, django_capture_on_commit_callbacks, monkeypatch):
    from apps.payments import views

    monkeypatch.setattr(views.services, "get_gateway", lambda name=None: __import__("apps.payments.gateways", fromlist=["x"]).MockGateway())
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    payment = Payment.objects.get(provider_order_id=result["payment"]["provider_order_id"])
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_webhook1", "order_id": payment.provider_order_id, "amount": 65900, "currency": "INR", "status": "captured", "method": "upi",
        "card": {"last4": "1111"}}}}}
    raw = client.__class__(enforce_csrf_checks=False)
    assert _webhook(raw, payload, "evt_1", secret="wrong").status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        assert _webhook(raw, payload, "evt_1").status_code == 200
    assert _webhook(raw, payload, "evt_1").content == b"duplicate"
    order = Order.objects.get(pk=payment.order_id)
    assert order.payment_status == "paid" and order.status == OrderStatus.DESIGN_VALIDATION
    assert Notification.objects.filter(order=order, template_code="order_confirmation", channel="email").count() == 1
    event = PaymentEvent.objects.get(event_id="wh:evt_1")
    assert event.payload["payload"]["payment"]["entity"]["card"] == "[omitted]"


def test_amount_mismatch_goes_to_review(client, make_design, django_capture_on_commit_callbacks, monkeypatch):
    from apps.payments import views

    monkeypatch.setattr(views.services, "get_gateway", lambda name=None: __import__("apps.payments.gateways", fromlist=["x"]).MockGateway())
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    payload = {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_cheap", "order_id": result["payment"]["provider_order_id"], "amount": 100, "currency": "INR"}}}}
    _webhook(client.__class__(enforce_csrf_checks=False), payload, "evt_cheap")
    order = Order.objects.get(number=result["order_number"])
    assert order.payment_status == "review" and order.status == OrderStatus.PENDING_PAYMENT


def test_orders_are_private(client, other_client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    other_client.login("9811111111")
    assert other_client.get(f"/api/v1/orders/{result['order_number']}/").status_code == 404
    assert other_client.post(f"/api/v1/orders/{result['order_number']}/pay/").status_code == 404
    assert other_client.get("/api/v1/orders/").json()["results"] == []


def test_state_machine_rules():
    user = User.objects.create(phone="+919800000001")
    from django.utils import timezone

    order = Order.objects.create(user=user, subtotal=1, total=1, customer_name="x", email="x@example.com", phone=user.phone,
                                 terms_accepted_at=timezone.now(), rights_declaration_accepted_at=timezone.now(), idempotency_key="k" * 16,
                                 cart_fingerprint="f")
    with pytest.raises(DomainError):
        transition(order, OrderStatus.DISPATCHED, actor_type="staff")
    with pytest.raises(DomainError):
        transition(order, OrderStatus.PAYMENT_CONFIRMED, actor_type="staff")  # only the payment system may confirm
    transition(order, OrderStatus.CANCELLED, actor_type="customer")
    assert order.history.last().to_status == "cancelled"


def test_checkout_validates_address(client, make_design):
    design = make_design()
    client.post("/api/v1/cart/items/", {"design_id": design["id"]})
    client.login("9876543210")
    bad = checkout_body(address={**ADDRESS, "pincode": "012345"})
    assert client.post("/api/v1/checkout/", bad).json()["error"]["code"] == "invalid_pincode"
    bad = checkout_body(address={**ADDRESS, "state": "Atlantis"})
    assert client.post("/api/v1/checkout/", bad).json()["error"]["code"] == "invalid_state"
    assert client.post("/api/v1/checkout/", checkout_body(accept_rights=False)).json()["error"]["code"] == "consent_required"
