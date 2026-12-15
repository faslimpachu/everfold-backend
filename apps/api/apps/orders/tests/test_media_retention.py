"""Order photos, page previews and print files are deleted 180 days after the order is finished (privacy policy)."""
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.designs.models import Design, DesignAsset, DesignPage
from apps.designs.validation import referenced_asset_ids
from apps.fulfillment.models import PrintJob
from apps.orders.models import Order, OrderStatus, OrderStatusHistory
from apps.orders.retention import purge_expired_order_media
from apps.orders.services import clear_ordered_items_from_cart
from apps.orders.tests.test_checkout_flow import place_order
from common.storage import private_storage

pytestmark = pytest.mark.django_db


def _order_with_files(client, make_design, capture, status=OrderStatus.DELIVERED, days_ago=181):
    result, _ = place_order(client, make_design, capture)
    order = Order.objects.get(number=result["order_number"])
    clear_ordered_items_from_cart(order)  # what payment does: the design leaves the basket as "ordered"
    item = order.items.get()
    storage = private_storage()
    # a page preview and a print PDF, as production would leave them
    storage.save(f"previews/{item.design.public_id}/page-0.png", b"png", "image/png")
    DesignPage.objects.create(design=item.design, page_index=0, kind="cover", thumbnail_key=f"previews/{item.design.public_id}/page-0.png")
    storage.save(f"production/{order.number}/{item.pk}.pdf", b"%PDF", "application/pdf")
    PrintJob.objects.create(order=order, order_item=item, status="printed", pdf_key=f"production/{order.number}/{item.pk}.pdf", pdf_size=4)
    _finish(order, status, days_ago)
    return order


def _finish(order, status, days_ago):
    when = timezone.now() - timedelta(days=days_ago)
    Order.objects.filter(pk=order.pk).update(status=status, cancelled_at=when if status == OrderStatus.CANCELLED else None)
    h = OrderStatusHistory.objects.create(order=order, from_status="dispatched", to_status=status)
    OrderStatusHistory.objects.filter(pk=h.pk).update(created_at=when)
    order.refresh_from_db()


def _photos(order):
    return DesignAsset.objects.filter(public_id__in=referenced_asset_ids(order.items.get().design_version.document))


def test_files_are_deleted_after_180_days_and_records_kept(client, make_design, django_capture_on_commit_callbacks):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks)
    photo = _photos(order).get()
    job = PrintJob.objects.get(order=order)
    keys = [photo.original_key, photo.editor_key, photo.thumb_key, job.pdf_key, DesignPage.objects.get(design=order.items.get().design).thumbnail_key]
    assert all(private_storage().exists(k) for k in keys)

    result = purge_expired_order_media()

    assert result.orders == [order.number] and (result.photos, result.previews, result.print_files) == (1, 1, 1)
    assert not any(private_storage().exists(k) for k in keys)
    photo.refresh_from_db()
    job.refresh_from_db()
    order.refresh_from_db()
    assert photo.deleted_at is not None and job.pdf_key == "" and order.media_purged_at is not None
    assert not DesignPage.objects.filter(design=order.items.get().design).exists()
    # the order, its item, history and payment record stay
    assert order.items.count() == 1 and order.history.exists() and order.payment_status
    # running again does nothing
    assert purge_expired_order_media().orders == []


@pytest.mark.parametrize("status,days", [(OrderStatus.DELIVERED, 179), (OrderStatus.DISPATCHED, 400), (OrderStatus.PRINTING, 400)])
def test_orders_inside_the_window_or_unfinished_are_kept(client, make_design, django_capture_on_commit_callbacks, status, days):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks, status=status, days_ago=days)
    assert purge_expired_order_media().orders == []
    assert _photos(order).alive().count() == 1 and PrintJob.objects.get(order=order).pdf_key


def test_cancelled_orders_follow_the_same_clock(client, make_design, django_capture_on_commit_callbacks):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks, status=OrderStatus.CANCELLED, days_ago=200)
    assert purge_expired_order_media().orders == [order.number]
    assert _photos(order).alive().count() == 0


def test_a_photo_still_in_a_draft_design_is_kept(client, make_design, django_capture_on_commit_callbacks):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks)
    photo = _photos(order).get()
    # the customer reuses the same photo in next year's calendar, still being designed
    draft = Design.objects.get(pk=order.items.get().design_id)
    Design.objects.create(user=order.user, document=draft.document, product=draft.product, variant=draft.variant, status="draft")

    result = purge_expired_order_media()

    assert result.orders == [order.number] and result.photos == 0 and result.kept_photos == 1 and result.print_files == 1
    photo.refresh_from_db()
    assert photo.deleted_at is None and private_storage().exists(photo.original_key)


def test_a_photo_shared_with_a_recent_order_is_kept(client, make_design, django_capture_on_commit_callbacks):
    old = _order_with_files(client, make_design, django_capture_on_commit_callbacks)
    photo = _photos(old).get()
    # a reorder of the same calendar, delivered 10 days ago: it uses the same photo
    item = old.items.get()
    recent = Order.objects.get(pk=old.pk)
    recent.pk = None
    recent.number, recent.tracking_token, recent.idempotency_key = "CALRECENT01", "recent-token", "recent-key"
    recent.save()
    item.pk = None
    item.order = recent
    item.save()
    _finish(recent, OrderStatus.DELIVERED, 10)

    result = purge_expired_order_media()

    assert result.orders == [old.number] and result.kept_photos == 1 and result.photos == 0
    photo.refresh_from_db()
    assert photo.deleted_at is None and private_storage().exists(photo.original_key)


def test_a_basket_design_from_an_unpaid_cancelled_order_is_kept(client, make_design, django_capture_on_commit_callbacks):
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    order = Order.objects.get(number=result["order_number"])  # never paid: the design is still in the basket
    _finish(order, OrderStatus.CANCELLED, 200)
    result = purge_expired_order_media()
    assert result.orders == [order.number] and result.photos == 0 and result.kept_photos == 1


def test_dry_run_changes_nothing(client, make_design, django_capture_on_commit_callbacks):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks)
    out = StringIO()
    call_command("purge_order_media", "--dry-run", stdout=out)
    assert "Would delete files of 1 order(s)" in out.getvalue() and order.number in out.getvalue()
    order.refresh_from_db()
    assert order.media_purged_at is None and _photos(order).alive().count() == 1


def test_staff_see_why_files_are_gone(client, make_design, django_capture_on_commit_callbacks, django_user_model):
    order = _order_with_files(client, make_design, django_capture_on_commit_callbacks)
    call_command("purge_order_media", stdout=StringIO())
    django_user_model.objects.create(phone="+919812300078", is_staff=True, is_superuser=True, staff_role="super_admin")
    client.login("9812300078")
    data = client.get(f"/api/v1/admin/orders/{order.number}/").json()
    assert data["media_purged_at"] and data["items"][0]["assets"] == [] and data["items"][0]["page_previews"] == []
    job = PrintJob.objects.get(order=order)
    r = client.get(f"/api/v1/admin/print-jobs/{job.pk}/file/")
    assert r.status_code == 410 and r.json()["error"]["code"] == "media_purged"
