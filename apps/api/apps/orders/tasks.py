from __future__ import annotations

from celery import shared_task

from .retention import purge_expired_order_media as _purge


@shared_task
def purge_expired_order_media() -> dict:
    """Daily: delete photos, page previews and print files of orders finished more than 180 days ago."""
    return _purge().as_dict()
