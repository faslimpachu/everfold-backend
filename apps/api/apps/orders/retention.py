"""Order photo retention (the privacy policy's promise).

Photos and print files used in an order are kept for ORDER_ASSET_RETENTION_DAYS (180) after the order is
delivered, so a damaged or defective calendar can be reprinted, then deleted:

- the customer photos the order's designs use (original, editor copy and thumbnail),
- the page preview images of those designs (they show the photos),
- the production print PDFs.

Order, invoice, payment and status records stay (tax law requires them); the order is stamped with
`media_purged_at`, so staff see why the files are gone. Cancelled and refunded orders follow the same clock
from cancellation.

A photo or design is never deleted while something still needs it: an order not yet finished, or still inside
its own retention window, or a design the customer is still working on (draft or in the basket).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import Max, Q
from django.utils import timezone

from apps.designs.assets import delete_asset_files
from apps.designs.models import Design, DesignAsset, DesignPage
from apps.designs.validation import referenced_asset_ids
from apps.fulfillment.models import PrintJob
from common.storage import private_storage

from .models import Order, OrderItem, OrderStatus

logger = logging.getLogger(__name__)

FINISHED = (OrderStatus.DELIVERED, OrderStatus.CANCELLED, OrderStatus.REFUNDED)


@dataclass
class PurgeResult:
    orders: list[str] = field(default_factory=list)
    photos: int = 0
    previews: int = 0
    print_files: int = 0
    kept_photos: int = 0  # still needed by another order or design

    def as_dict(self) -> dict:
        return {"orders": len(self.orders), "photos": self.photos, "previews": self.previews,
                "print_files": self.print_files, "kept_photos": self.kept_photos}


def finished_at(order: Order) -> datetime | None:
    """When the order reached its final state: delivered, cancelled or refunded (latest time it did)."""
    if order.status not in FINISHED:
        return None
    when = order.history.filter(to_status=order.status).aggregate(t=Max("created_at"))["t"]
    if when is None and order.status == OrderStatus.CANCELLED:
        when = order.cancelled_at
    return when


def due_orders(now: datetime | None = None) -> list[Order]:
    """Finished orders past the retention window whose files are not yet deleted."""
    cutoff = (now or timezone.now()) - timedelta(days=settings.ORDER_ASSET_RETENTION_DAYS)
    candidates = (Order.objects.filter(status__in=FINISHED, media_purged_at__isnull=True)
                  .annotate(done=Max("history__created_at", filter=Q(history__to_status__in=FINISHED))))
    due = []
    for order in candidates.filter(Q(done__lt=cutoff) | Q(done__isnull=True, cancelled_at__lt=cutoff)):
        when = finished_at(order)
        if when is not None and when < cutoff:
            due.append(order)
    return due


def _order_assets(order: Order) -> set[str]:
    ids: set[str] = set()
    for item in order.items.select_related("design_version"):
        ids |= referenced_asset_ids(item.design_version.document)
    return ids


def _protected(due_ids: set[int]) -> tuple[set[str], set[int]]:
    """Photos and designs something else still needs: orders not being purged now, and designs in progress."""
    photos: set[str] = set()
    designs: set[int] = set()
    live_items = (OrderItem.objects.exclude(order_id__in=due_ids).filter(order__media_purged_at__isnull=True)
                  .select_related("design_version"))
    for item in live_items:
        photos |= referenced_asset_ids(item.design_version.document)
        if item.design_id:
            designs.add(item.design_id)
    for design in Design.objects.alive().filter(status__in=("draft", "in_cart")).only("id", "document"):
        photos |= referenced_asset_ids(design.document)
        designs.add(design.pk)
    return photos, designs


def _delete_key(key: str) -> bool:
    if not key:
        return False
    try:
        private_storage().delete(key)
        return True
    except Exception:  # noqa: BLE001 - best effort; the record is still marked
        logger.warning("Could not delete stored object %s", key, exc_info=True)
        return False


def purge_expired_order_media(*, dry_run: bool = False, now: datetime | None = None) -> PurgeResult:
    result = PurgeResult()
    due = due_orders(now)
    if not due:
        return result
    due_ids = {o.pk for o in due}
    keep_photos, keep_designs = _protected(due_ids)
    stamp = now or timezone.now()

    for order in due:
        result.orders.append(order.number)
        photo_ids = _order_assets(order)
        result.kept_photos += len(photo_ids & keep_photos)
        photos = DesignAsset.objects.alive().filter(public_id__in=photo_ids - keep_photos)
        design_ids = {i.design_id for i in order.items.all() if i.design_id} - keep_designs
        previews = DesignPage.objects.filter(design_id__in=design_ids)
        jobs = PrintJob.objects.filter(order=order).exclude(pdf_key="")

        n_photos, n_previews, n_files = photos.count(), previews.count(), jobs.count()
        result.photos += n_photos
        result.previews += n_previews
        result.print_files += n_files
        if dry_run:
            continue

        for asset in photos:
            delete_asset_files(asset)
            asset.soft_delete()
        for page in previews:
            _delete_key(page.thumbnail_key)
        previews.delete()
        for design in Design.objects.filter(pk__in=design_ids).exclude(thumbnail_key=""):
            _delete_key(design.thumbnail_key)
            Design.objects.filter(pk=design.pk).update(thumbnail_key="")
        for job in jobs:
            _delete_key(job.pdf_key)
        jobs.update(pdf_key="", pdf_size=0)
        order.items.update(thumbnail_key="")
        Order.objects.filter(pk=order.pk).update(media_purged_at=stamp)

        from apps.audit.services import audit

        audit("order.media_purged", order, actor_type="system",
              changes={"retention_days": settings.ORDER_ASSET_RETENTION_DAYS, "photos": n_photos, "previews": n_previews, "print_files": n_files})
    if not dry_run:
        logger.info("Order media retention: %s", result.as_dict())
    return result
