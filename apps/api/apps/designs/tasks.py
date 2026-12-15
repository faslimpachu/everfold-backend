from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from .assets import delete_asset_files
from .models import Design, DesignAsset

logger = logging.getLogger(__name__)


@shared_task
def purge_expired_guest_assets() -> int:
    """Photo retention policy: guest uploads/designs not claimed within the retention window are deleted."""
    cutoff = timezone.now() - timedelta(days=settings.GUEST_ASSET_RETENTION_DAYS)
    assets = DesignAsset.objects.filter(user__isnull=True, created_at__lt=cutoff, used_in_order=False)
    count = 0
    for asset in assets.iterator():
        delete_asset_files(asset)
        asset.delete()
        count += 1
    Design.objects.filter(user__isnull=True, updated_at__lt=cutoff).delete()
    if count:
        logger.info("Purged %s expired guest assets", count)
    return count
