"""Default setup: every customer message goes by WhatsApp to the one number the customer signs in with. No email."""
import importlib
import uuid

import pytest
from django.conf import settings

from apps.notifications import whatsapp_templates
from apps.notifications.models import TEMPLATE_CODES, Notification, NotificationTemplate
from apps.notifications.providers import DeliveryResult
from apps.orders.models import Order, OrderStatus
from apps.orders.state_machine import STATUS_NOTIFICATIONS, transition

pytestmark = pytest.mark.django_db
SIGNIN = "9876500888"
ADDRESS = {"full_name": "Gift Recipient", "phone": "9123456780", "line1": "12 MG Road", "city": "Kochi", "state": "Kerala", "pincode": "682001"}


class Recorder:
    name = "recorder"

    def __init__(self):
        self.sent = []

    def send_template(self, to, template_name, language, params, button_params=None):
        self.sent.append({"to": to, "template": template_name, "params": params})
        return DeliveryResult("recorder", f"wamid.{len(self.sent)}")

    def send_text(self, to, text):
        self.sent.append({"to": to, "template": "text", "params": [text]})
        return DeliveryResult("recorder", f"wamid.{len(self.sent)}")


@pytest.fixture
def wa(monkeypatch):
    rec = Recorder()
    monkeypatch.setattr("apps.notifications.services.get_whatsapp_provider", lambda: rec)
    return rec


@pytest.fixture
def email_sends(monkeypatch):
    calls = []
    monkeypatch.setattr("apps.notifications.services.get_email_provider", lambda: calls.append(1))
    return calls


def paid_order(client, make_design, capture, **body):
    design = make_design()
    assert client.post("/api/v1/cart/items/", {"design_id": design["id"], "quantity": 1}).status_code == 201
    client.login(SIGNIN)
    payload = {"idempotency_key": uuid.uuid4().hex, "customer_name": "Asha Nair", "phone": "9000000001", "address": ADDRESS,
               "accept_terms": True, "accept_rights": True, **body}
    with capture(execute=True):
        r = client.post("/api/v1/checkout/", payload)
    assert r.status_code == 201, r.content
    payment = r.json()["payment"]
    sim = client.post("/api/v1/payments/mock/complete/", {"provider_order_id": payment["provider_order_id"], "outcome": "success"}).json()
    with capture(execute=True):
        v = client.post("/api/v1/payments/verify/", {"provider_order_id": sim["provider_order_id"], "provider_payment_id": sim["provider_payment_id"],
                                                     "signature": sim["signature"]})
    assert v.status_code == 200, v.content
    return Order.objects.get(number=r.json()["order_number"])


def test_default_is_whatsapp_only():
    assert settings.NOTIFICATION_CHANNELS == ["whatsapp"]
    assert settings.WHATSAPP_UPDATES_REQUIRED is True


def test_site_tells_the_storefront(client):
    data = client.get("/api/v1/site/").json()
    assert data["notification_channels"] == ["whatsapp"] and data["whatsapp_updates_required"] is True


def test_checkout_needs_no_email_and_always_uses_whatsapp(client, make_design, django_capture_on_commit_callbacks, wa, email_sends):
    order = paid_order(client, make_design, django_capture_on_commit_callbacks, whatsapp_opt_in=False)  # no email field at all
    assert order.email == "" and order.whatsapp_opt_in is True
    rows = list(Notification.objects.filter(order=order))
    assert [(n.channel, n.template_code, n.status) for n in rows] == [("whatsapp", "order_confirmation", "sent")]
    assert rows[0].recipient == "+919876500888"  # the sign-in number, not the typed mobile or the gift recipient
    [msg] = wa.sent
    assert msg["to"] == "+919876500888" and msg["template"] == "order_confirmation"
    assert msg["params"][1] == order.number and msg["params"][2].startswith("pay_")  # payment confirmation in the same message
    assert not email_sends


def test_every_step_reaches_the_same_number(client, make_design, django_capture_on_commit_callbacks, wa, email_sends):
    order = paid_order(client, make_design, django_capture_on_commit_callbacks)
    staff = client.__class__()
    staff.login("9999999999")
    for status in ("ready_for_printing", "sent_to_printer", "printing", "quality_check", "packed"):
        with django_capture_on_commit_callbacks(execute=True):
            assert staff.post(f"/api/v1/admin/orders/{order.number}/transition/", {"status": status}).status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        r = staff.post(f"/api/v1/admin/orders/{order.number}/shipments/", {"courier_name": "Delhivery", "tracking_number": "AWB1", "dispatch": True})
    shipment = r.json()["shipments"][0]["id"]
    for status in ("out_for_delivery", "delivered"):
        with django_capture_on_commit_callbacks(execute=True):
            assert staff.patch(f"/api/v1/admin/shipments/{shipment}/", {"status": status}).status_code == 200
    assert [m["template"] for m in wa.sent] == ["order_confirmation", "production_started", "order_dispatched", "out_for_delivery", "order_delivered"]
    assert {m["to"] for m in wa.sent} == {"+919876500888"}
    out = next(m for m in wa.sent if m["template"] == "out_for_delivery")
    assert out["params"][:3] == ["Asha Nair", order.number, "Delhivery"]
    assert Notification.objects.filter(order=order).exclude(channel="whatsapp").count() == 0
    assert not email_sends


def test_paid_cancellation_and_refund_are_messaged(client, make_design, django_capture_on_commit_callbacks, wa):
    order = paid_order(client, make_design, django_capture_on_commit_callbacks)
    for status in ("cancellation_requested", "cancelled", "refund_requested"):
        with django_capture_on_commit_callbacks(execute=True):
            transition(order, status, actor_type="staff")
    assert [m["template"] for m in wa.sent] == ["order_confirmation", "order_cancelled", "refund_update"]


def test_unpaid_cancellation_sends_nothing(client, make_design, django_capture_on_commit_callbacks, wa):
    design = make_design()
    client.post("/api/v1/cart/items/", {"design_id": design["id"], "quantity": 1})
    client.login(SIGNIN)
    with django_capture_on_commit_callbacks(execute=True):
        r = client.post("/api/v1/checkout/", {"idempotency_key": uuid.uuid4().hex, "customer_name": "Asha Nair", "phone": SIGNIN,
                                              "address": ADDRESS, "accept_terms": True, "accept_rights": True})
    order = Order.objects.get(number=r.json()["order_number"])
    with django_capture_on_commit_callbacks(execute=True):
        transition(order, OrderStatus.CANCELLED, actor_type="customer")
    assert not wa.sent and not Notification.objects.filter(order=order).exists()


def test_email_still_validated_when_email_is_on(client, make_design, settings):
    settings.NOTIFICATION_CHANNELS = ["whatsapp", "email"]
    settings.WHATSAPP_UPDATES_REQUIRED = False
    design = make_design()
    client.post("/api/v1/cart/items/", {"design_id": design["id"], "quantity": 1})
    client.login(SIGNIN)
    r = client.post("/api/v1/checkout/", {"idempotency_key": uuid.uuid4().hex, "customer_name": "Asha", "phone": SIGNIN, "address": ADDRESS,
                                          "accept_terms": True, "accept_rights": True})
    assert r.status_code == 400 and "email" in r.json()["error"]["fields"]


def test_every_order_message_has_whatsapp_wording_and_a_template_row():
    codes = {c for c, _ in TEMPLATE_CODES}
    assert set(STATUS_NOTIFICATIONS.values()) | {"order_confirmation", "out_for_delivery"} <= codes
    migration = importlib.import_module("apps.notifications.migrations.0003_whatsapp_order_templates")
    assert migration.WHATSAPP == whatsapp_templates.TEMPLATE_PARAMS  # the data migration matches the Meta templates
    for code in codes:
        assert whatsapp_templates.body_text(code), code
        row = NotificationTemplate.objects.get(code=code, channel="whatsapp", is_active=True)
        assert row.whatsapp_template_name == code
        assert row.whatsapp_params == whatsapp_templates.TEMPLATE_PARAMS[code]
        n = whatsapp_templates.body_text(code).count("{{")
        assert n == len(whatsapp_templates.TEMPLATE_PARAMS[code]), code


def test_template_examples_use_the_real_domain():
    assert "everfolds.shop" in whatsapp_templates.EX["tracking_url"]
