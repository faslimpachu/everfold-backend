"""Delete the photos, page previews and print files of orders delivered (or cancelled) more than
ORDER_ASSET_RETENTION_DAYS ago, as the privacy policy promises. Order and invoice records are kept.

    python manage.py purge_order_media --dry-run   # what would be deleted
    python manage.py purge_order_media

Run daily. Celery beat does this when a worker is deployed; without one, run it from a scheduled job
(Render Cron Job, Railway cron, or the server's crontab).
"""
from django.conf import settings
from django.core.management.base import BaseCommand

from apps.orders.retention import purge_expired_order_media


class Command(BaseCommand):
    help = "Delete order photos and print files past the retention period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only report what would be deleted")

    def handle(self, *args, **opts):
        result = purge_expired_order_media(dry_run=opts["dry_run"])
        counts = result.as_dict()
        verb = "Would delete" if opts["dry_run"] else "Deleted"
        self.stdout.write(self.style.SUCCESS(
            f"{verb} files of {counts['orders']} order(s) finished more than {settings.ORDER_ASSET_RETENTION_DAYS} days ago: "
            f"{counts['photos']} photo(s), {counts['previews']} page preview(s), {counts['print_files']} print file(s). "
            f"Kept {counts['kept_photos']} photo(s) still used elsewhere."))
        for number in result.orders:
            self.stdout.write(f"  {number}")
