"""Publish the EVERFOLD art-directed collections as storefront templates.

Reads apps/design_templates/seed/collections/<set>.json (built by packages/design-core/scripts/build-collections.ts)
and the rendered previews in docs/collections/<set>/<slug>/ (scripts/render_collection_previews.py).

Idempotent: a template is created once; a new immutable TemplateVersion is published only when the document
changed; preview images are refreshed. Customer designs keep the exact version they started from.

    python manage.py load_collections                 # publish the pilot set
    python manage.py load_collections --draft         # load but keep hidden from customers
    python manage.py load_collections --only riviera  # one collection
"""
from __future__ import annotations

import io
import json
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image

from apps.design_templates.models import Template, TemplateCategory, TemplateImage
from apps.design_templates.services import _strip_customer_content, publish_version

SEED_DIR = Path(__file__).resolve().parents[2] / "seed" / "collections"

CATEGORIES = {  # collection category -> storefront category (slug, name, sort)
    "family": ("family-collection", "Family", 1),
    "couples": ("couples-collection", "Couples", 2),
    "corporate": ("corporate-collection", "Corporate", 3),
    "lifestyle": ("lifestyle-collection", "Aesthetic Lifestyle", 4),
    "typography": ("typography-collection", "Creative Typography", 5),
}
SITE_STYLE = {  # Template.design_style choices
    "golden-hours": "family", "little-chapters": "family", "twelve-months-of-us": "romantic", "film-journal": "romantic",
    "meridian": "corporate", "monolith": "corporate", "riviera": "photographic", "herbarium": "botanical",
    "twenty-seven": "minimal", "bauhaus-days": "artistic",
}
GALLERY = [("month-01", "month"), ("month-05", "month"), ("month-08", "month"), ("month-12", "month")]


def _jpeg(path: Path, max_px: int = 1600) -> ContentFile:
    img = Image.open(path).convert("RGB")
    img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Publish the EVERFOLD art-directed calendar collections as templates"

    def add_arguments(self, parser):
        parser.add_argument("--set", default="pilot")
        parser.add_argument("--only", nargs="*", default=None)
        parser.add_argument("--draft", action="store_true", help="load without publishing to customers")

    def handle(self, *args, **opts):
        seed = SEED_DIR / f"{opts['set']}.json"
        if not seed.exists():
            raise CommandError(f"{seed} not found: run `npx tsx scripts/build-collections.ts` in packages/design-core")
        previews = Path(settings.REPO_ROOT) / "docs" / "collections" / opts["set"]
        data = json.loads(seed.read_text(encoding="utf-8"))
        corporate_products = list(_corporate_products())
        for i, col in enumerate(data["collections"]):
            if opts["only"] and col["slug"] not in opts["only"]:
                continue
            self._load(col, i, previews / col["slug"], corporate_products, publish=not opts["draft"])
        # new categories get their default "printed as" products (admins can change them later)
        from apps.catalog.models import Product
        from apps.design_templates.compat import apply_default_mapping

        apply_default_mapping(TemplateCategory, Product)

    @transaction.atomic
    def _load(self, col: dict, index: int, preview_dir: Path, corporate_products: list, *, publish: bool) -> None:
        cslug, cname, csort = CATEGORIES[col["category"]]
        category, _ = TemplateCategory.objects.update_or_create(slug=cslug, defaults={"name": cname, "sort_order": csort, "is_active": True})
        slug = f"everfold-{col['slug']}-{col['formatCode'].lower().replace('_', '-')}"
        features = [
            f"Cover + 12 months, {'A5 portrait' if col['orientation'] == 'portrait' else 'A5 landscape'} desk format",
            f"{col['editablePhotoCount']} replaceable photo frames" if col["editablePhotoCount"] else "Typography-led: no photos needed",
            f"Type: {', '.join(col['fonts']['all'])}",
            "Birthdays and anniversaries highlighted in the design's own style",
            "India public holidays included; Kerala holidays optional",
        ]
        template, created = Template.objects.update_or_create(
            slug=slug,
            defaults={
                "name": col["name"], "category": category, "description": col["description"], "format_code": col["formatCode"],
                "tags": sorted(set(col["tags"] + [col["category"], "everfold-collection", col["style"]])),
                "is_active": publish, "is_featured": True, "is_archived": False, "design_category": "calendar", "sort_order": index,
                "design_style": SITE_STYLE.get(col["slug"], ""),
                "overview": f"**{col['tagline']}.**\n\n{col['description']}",
                "features": features,
                "seo_title": f"{col['name']} 2027 personalised desk calendar"[:70],
                "seo_description": f"{col['tagline']}. {col['categoryName']} desk calendar, personalised with your photos and dates."[:170],
            },
        )
        current = template.current_version.document if template.current_version else None
        changed = current is None or _comparable(current) != _comparable(col["document"])
        if changed:
            v = publish_version(template, col["document"], notes=f"EVERFOLD collection v{col['version']}",
                                allowed_fonts=col["fonts"]["all"], palette=[p["hex"] for p in col["palette"]])
            note = f"published version {v.version}"
        else:
            note = "document unchanged"
        if col["category"] == "corporate" and corporate_products:
            template.products.set(corporate_products)

        cover = preview_dir / "cover.png"
        if cover.exists():
            if template.preview_image:
                template.preview_image.delete(save=False)
            template.preview_image.save(f"{col['slug']}-cover.jpg", _jpeg(cover), save=True)
            for img in template.images.all():
                img.image.delete(save=False)
                img.delete()
            for order, (name, kind) in enumerate(GALLERY):
                path = preview_dir / f"{name}.png"
                if path.exists():
                    month = name.split("-")[1]
                    TemplateImage.objects.create(template=template, kind=kind, sort_order=order,
                                                 alt_text=f"{col['name']}: month {month} page with sample photos",
                                                 image=ContentFile(_jpeg(path).read(), name=f"{col['slug']}-{name}.jpg"))
        else:
            note += " (no previews found: run scripts/render_collection_previews.py)"
        self.stdout.write(f"{'created' if created else 'updated'} {slug}: {note}{'' if publish else ' [draft]'}")


def _comparable(doc: dict) -> str:
    """Compare documents the way they are stored (customer content stripped, template ref ignored)."""
    d = {k: v for k, v in _strip_customer_content(doc).items() if k not in ("template", "events", "meta")}
    return json.dumps(d, sort_keys=True)


def _corporate_products():
    from apps.catalog.models import Product

    return Product.objects.filter(slug="corporate-calendar")
