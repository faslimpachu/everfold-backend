"""Admin order page: choose which channels (email, WhatsApp, both, none) a notification or status update goes to."""
import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.notifications.models import Notification, OutboxEvent
from apps.notifications.providers import DeliveryError
from apps.orders.models import Order, OrderAddress, OrderStatus

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _email_and_whatsapp(settings):
    """These tests cover the two-channel setup (NOTIFICATION_CHANNELS=whatsapp,email)."""
    settings.NOTIFICATION_CHANNELS = ["whatsapp", "email"]
    settings.WHATSAPP_UPDATES_REQUIRED = False


@pytest.fixture
def admin(client):
    client.login("9999999999")  # seeded staff owner
    return client


@pytest.fixture
def order():
    user = User.objects.create(phone="+919800000099")
    o = Order.objects.create(user=user, subtotal=799, total=878, customer_name="Ravi", email="ravi@example.com", phone="+919800000099",
                                whatsapp_opt_in=True, status=OrderStatus.PACKED, payment_status="paid",
                                terms_accepted_at=timezone.now(), rights_declaration_accepted_at=timezone.now(),
                                idempotency_key="a" * 16, cart_fingerprint="f")
    OrderAddress.objects.create(order=o, full_name="Ravi", phone="9800000099", line1="1 Test Street", city="Kochi", state="Kerala", pincode="682036")
    return o


def notify(admin, order, channel, template="order_dispatched"):
    return admin.post(f"/api/v1/admin/orders/{order.number}/notify/", {"template": template, "channel": channel})


def channels_of(order, template="order_dispatched"):
    return sorted(Notification.objects.filter(order=order, template_code=template).values_list("channel", flat=True))


@pytest.mark.parametrize(("choice", "expected"), [("all", ["email", "whatsapp"]), ("both", ["email", "whatsapp"]), ("", ["email", "whatsapp"]),
                                                  ("email", ["email"]), ("whatsapp", ["whatsapp"]), ("email,whatsapp", ["email", "whatsapp"])])
def test_resend_goes_only_to_selected_channels(admin, order, choice, expected):
    r = notify(admin, order, choice)
    assert r.status_code == 200, r.content
    assert channels_of(order) == expected  # no "skipped" rows for channels that were not chosen
    results = r.json()["notification_results"]
    assert sorted(x["channel"] for x in results) == expected
    assert all(x["status"] == "sent" for x in results)
    assert Notification.objects.filter(order=order, status="sent").count() == len(expected)


def test_whatsapp_only_refused_without_opt_in(admin, order):
    order.whatsapp_opt_in = False
    order.save()
    r = notify(admin, order, "whatsapp")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "channel_unavailable"
    assert "opted in" in r.json()["error"]["message"]
    assert not Notification.objects.filter(order=order).exists()


def test_both_without_opt_in_sends_email_and_reports_whatsapp(admin, order):
    order.whatsapp_opt_in = False
    order.save()
    r = notify(admin, order, "all")
    assert r.status_code == 200
    assert channels_of(order) == ["email"]
    results = {x["channel"]: x["status"] for x in r.json()["notification_results"]}
    assert results == {"email": "sent", "whatsapp": "unavailable"}


def test_failed_channel_is_reported(admin, order, monkeypatch):
    class Down:
        name = "down"

        def send_text(self, *a, **k):
            raise DeliveryError("provider down")

        send_template = send_text

    monkeypatch.setattr("apps.notifications.services.get_whatsapp_provider", lambda: Down())
    results = {x["channel"]: x for x in notify(admin, order, "all").json()["notification_results"]}
    assert results["email"]["status"] == "sent"
    assert results["whatsapp"]["status"] == "failed" and "provider down" in results["whatsapp"]["error"]


@pytest.mark.parametrize("bad", [{"channel": "sms"}, {"channel": "none"}, {"template": "nope"}])
def test_invalid_choices_rejected(admin, order, bad):
    r = admin.post(f"/api/v1/admin/orders/{order.number}/notify/", {"template": "order_dispatched", "channel": "email", **bad})
    assert r.status_code == 400
    assert not Notification.objects.filter(order=order).exists()


def test_detail_lists_reachable_channels_and_which_statuses_notify(admin, order):
    d = admin.get(f"/api/v1/admin/orders/{order.number}/").json()
    assert d["notification_channels"] == ["email", "whatsapp"]
    assert {t["value"]: t["notifies"] for t in d["allowed_transitions"]}["dispatched"] == "order_dispatched"


@pytest.mark.parametrize(("choice", "expected"), [("all", ["email", "whatsapp"]), ("email", ["email"]), ("whatsapp", ["whatsapp"]),
                                                  ("none", []), (None, ["email", "whatsapp"])])
def test_status_update_notifies_selected_channels(admin, order, choice, expected, django_capture_on_commit_callbacks):
    body = {"status": "dispatched"} | ({"notify": choice} if choice is not None else {})
    with django_capture_on_commit_callbacks(execute=True):
        r = admin.post(f"/api/v1/admin/orders/{order.number}/transition/", body)
    assert r.status_code == 200, r.content
    assert r.json()["status"] == "dispatched"
    assert channels_of(order) == expected
    assert OutboxEvent.objects.filter(aggregate_id=str(order.pk), event_type="order.notify").count() == (0 if choice == "none" else 1)
    assert Notification.objects.filter(order=order).exclude(status="sent").count() == 0


def test_shipment_dispatch_and_delivery_use_selected_channels(admin, order, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        r = admin.post(f"/api/v1/admin/orders/{order.number}/shipments/",
                       {"courier_name": "Test Courier", "tracking_number": "AWB9", "dispatch": True, "notify": "whatsapp"})
    assert r.json()["status"] == "dispatched"
    assert channels_of(order) == ["whatsapp"]
    shipment_id = r.json()["shipments"][0]["id"]
    with django_capture_on_commit_callbacks(execute=True):
        r = admin.patch(f"/api/v1/admin/shipments/{shipment_id}/", {"status": "delivered", "notify": "email"})
    assert r.json()["status"] == "delivered"
    assert channels_of(order, "order_delivered") == ["email"]


def test_invalid_channel_on_status_update_changes_nothing(admin, order):
    r = admin.post(f"/api/v1/admin/orders/{order.number}/transition/", {"status": "dispatched", "notify": "fax"})
    assert r.status_code == 400
    order.refresh_from_db()
    assert order.status == OrderStatus.PACKED
