"""
Storefront cache invalidation.

The Next.js storefront caches public API data (catalogue, CMS, templates, site settings) so pages
are fast. Whenever that data changes, from the admin dashboard, Django admin, a management
command or the shell. We tell the storefront to drop its cache, so the change is visible on the
next page view instead of after the time-based fallback (60–300 s).

Flow: post_save / post_delete signal → transaction.on_commit → Celery task → POST
STOREFRONT_REVALIDATE_URL with the shared secret → Next route handler calls revalidateTag().
"""
from __future__ import annotations

import logging
import threading

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete, post_save

log = logging.getLogger(__name__)

# Every public, cached storefront fetch carries this tag (apps/web/src/lib/server-api.ts).
CONTENT_TAG = "content"

# Models whose data appears on cached storefront pages. Cross-dependencies are common (the
# homepage embeds products and templates; the layout embeds site settings and banners), so any
# change invalidates the whole public-content tag. Content edits are rare; this keeps it correct.
WATCHED_MODELS = [
    "catalog.ProductCategory",
    "catalog.Product",
    "catalog.ProductImage",
    "catalog.ProductVariant",
    "catalog.ProductAddOn",
    "catalog.Review",
    "cms.SiteSettings",
    "cms.HomepageSection",
    "cms.Banner",
    "cms.CMSPage",
    "cms.FAQ",
    "cms.Testimonial",
    "design_templates.TemplateCategory",
    "design_templates.Template",
    "design_templates.TemplateVersion",
]

def request_storefront_revalidation(tags: list[str] | None = None) -> None:
    """Queue a storefront revalidation once the current transaction commits (never on rollback)."""
    if not settings.STOREFRONT_REVALIDATE_URL:
        return
    batch = sorted(set(tags or [CONTENT_TAG]))

    def _send() -> None:
        from .tasks import revalidate_storefront

        try:
            revalidate_storefront.delay(batch)
            # A storefront render already in flight (e.g. a link prefetch) may have read the old data and
            # would be cached as fresh once it finishes. A second invalidation a few seconds later drops it.
            delay = settings.STOREFRONT_REVALIDATE_SETTLE_SECONDS
            if delay > 0:
                if settings.CELERY_TASK_ALWAYS_EAGER:
                    timer = threading.Timer(delay, revalidate_storefront.delay, args=[batch])
                    timer.daemon = True
                    timer.start()
                else:
                    revalidate_storefront.apply_async(args=[batch], countdown=delay)
        except Exception:  # a broker outage must never break the admin save
            log.exception("Could not queue storefront revalidation")

    transaction.on_commit(_send)


def _on_change(sender, **kwargs) -> None:
    if kwargs.get("raw"):  # loaddata fixtures
        return
    request_storefront_revalidation()


def connect_signals() -> None:
    for label in WATCHED_MODELS:
        model = apps.get_model(label)
        uid = f"storefront-revalidate-{label}"
        post_save.connect(_on_change, sender=model, dispatch_uid=f"{uid}-save")
        post_delete.connect(_on_change, sender=model, dispatch_uid=f"{uid}-delete")
