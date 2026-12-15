from __future__ import annotations

import logging

import requests
from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=5, default_retry_delay=10, ignore_result=True)
def revalidate_storefront(self, tags: list[str]) -> None:
    """POST to the storefront's /api/revalidate so cached pages pick up content changes."""
    url = settings.STOREFRONT_REVALIDATE_URL
    if not url:
        return
    try:
        res = requests.post(
            url,
            json={"tags": tags},
            headers={"x-revalidate-secret": settings.STOREFRONT_REVALIDATE_SECRET},
            timeout=settings.STOREFRONT_REVALIDATE_TIMEOUT,
        )
        res.raise_for_status()
    except requests.RequestException as exc:
        # In eager mode (local dev without Redis) the storefront may simply not be running:
        # log and move on, the time-based fallback still refreshes pages.
        if settings.CELERY_TASK_ALWAYS_EAGER:
            logger.warning("Storefront revalidation failed (%s); pages refresh on their time-based fallback.", exc)
            return
        raise self.retry(exc=exc)
