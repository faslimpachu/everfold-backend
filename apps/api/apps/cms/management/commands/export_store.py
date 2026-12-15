"""Export the shop's catalogue and content (not customers, orders or carts) for a new server.

    python manage.py export_store                       # writes var/export/store-data.json + store-media.tar.gz

Included: site settings, homepage, pages, FAQs, testimonials, banners, categories, products, formats,
variants, add-ons, design templates and studio resources, holidays, shipping rates, coupons,
discounts, print partner and notification templates. Public media (product, template and CMS
images) is packed alongside. Load it on the new server with `import_store`.
"""
from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

STORE_MODELS = [
    "cms.SiteSettings", "cms.HomepageSection", "cms.Banner", "cms.CMSPage", "cms.FAQ", "cms.Testimonial",
    "catalog.ProductCategory", "catalog.ProductFormat", "catalog.Product", "catalog.ProductImage",
    "catalog.ProductVariant", "catalog.ProductAddOn",
    "design_templates.TemplateCategory", "design_templates.Template", "design_templates.TemplateVersion",
    "design_templates.TemplateElement", "design_templates.DesignResource", "design_templates.CreativeAsset",
    "design_templates.TemplateImage",
    "calendars.HolidaySet", "calendars.Holiday",
    "shipping.ShippingRate", "cart.Coupon", "cart.Discount",
    "fulfillment.FulfillmentPartner", "notifications.NotificationTemplate",
]
# Links to people are dropped: the new server has its own staff accounts.
DROP_FIELDS = {"created_by", "updated_by"}


class Command(BaseCommand):
    help = "Export catalogue and content for a new server (no customer data)."

    def add_arguments(self, parser):
        parser.add_argument("--out", default=str(Path(settings.BASE_DIR) / "var" / "export"))

    def handle(self, *args, **opts):
        out = Path(opts["out"])
        out.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        call_command("dumpdata", *STORE_MODELS, format="json", indent=None, stdout=buf)
        rows = json.loads(buf.getvalue())
        for row in rows:
            for f in DROP_FIELDS & set(row["fields"]):
                row["fields"][f] = None
        (out / "store-data.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

        media_root = Path(settings.MEDIA_ROOT)
        files = 0
        with tarfile.open(out / "store-media.tar.gz", "w:gz") as tar:
            for path in sorted(media_root.rglob("*")):
                rel = path.relative_to(media_root)
                if path.is_file() and rel.parts[0] != "e2e-test":
                    tar.add(path, arcname=str(rel).replace("\\", "/"))
                    files += 1
        counts: dict[str, int] = {}
        for row in rows:
            counts[row["model"]] = counts.get(row["model"], 0) + 1
        for model, n in sorted(counts.items()):
            self.stdout.write(f"  {model:<38} {n}")
        self.stdout.write(self.style.SUCCESS(f"Exported {len(rows)} records and {files} media files to {out}"))
