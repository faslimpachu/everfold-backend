"""Delete guest photos and designs older than GUEST_ASSET_RETENTION_DAYS that never became part of an order.

    python manage.py purge_guest_data

Run daily. Celery beat does this when a worker is deployed; without one, run it from a scheduled job
(Render Cron Job, Railway cron, or the server's crontab).
"""
from django.core.management.base import BaseCommand

from apps.designs.tasks import purge_expired_guest_assets


class Command(BaseCommand):
    help = "Purge expired guest uploads and designs."

    def handle(self, *args, **opts):
        count = purge_expired_guest_assets()
        self.stdout.write(self.style.SUCCESS(f"Purged {count} expired guest photos."))
