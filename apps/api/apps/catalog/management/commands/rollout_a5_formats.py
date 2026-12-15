"""
Move the desk-calendar catalogue onto the two launch formats (A5 Portrait, A5 Landscape). Idempotent.

  * "DESK" (210 × 148 mm) is A5 Landscape: variants, templates and draft designs are re-keyed to A5_LANDSCAPE.
  * Every desk product gets an A5 Portrait and an A5 Landscape variant; other sizes (DESK_L) are switched off, never deleted.
  * A5 Portrait templates are made from the matching A4 portrait designs. A4 and A5 share the ISO 1:√2 shape, so the
    artwork is scaled uniformly, never rotated or stretched, and is saved as a new template.
  * Placed orders are untouched: they keep their own print snapshot.
"""
from __future__ import annotations

import copy

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Product, ProductFormat, ProductVariant
from apps.design_templates.models import Template
from apps.design_templates.services import publish_version
from apps.designs.models import Design

DESK_PRODUCTS = ["family-desk-calendar", "couple-desk-calendar", "desk-calendar", "corporate-calendar", "premium-desk-calendar"]


def scale_document(doc: dict, k: float, page: dict, format_code: str) -> dict:
    """Uniformly scale every physical measurement of a design document by k and place it on `page`."""
    out = copy.deepcopy(doc)
    out["page"] = page
    out["product"] = {"productId": None, "variantId": None, "formatCode": format_code}
    out["template"] = None

    def sc(el: dict, *keys: str, lo: float | None = None, hi: float | None = None) -> None:
        for key in keys:
            if isinstance(el.get(key), (int, float)):
                v = round(el[key] * k, 3)
                if lo is not None:
                    v = max(lo, v)
                if hi is not None:
                    v = min(hi, v)
                el[key] = v

    for pg in out.get("pages", []):
        for el in pg.get("elements", []):
            sc(el, "x", "y")
            sc(el, "width", "height", lo=0.5)
            t = el.get("type")
            if t == "text":
                sc(el, "fontSize", lo=4)
                sc(el, "letterSpacing", "strokeWidth")
            elif t == "image":
                sc(el, "cornerRadius", "borderWidth")
            elif t in ("shape", "graphic"):
                sc(el, "strokeWidth", "cornerRadius")
            elif t == "pattern":
                sc(el, "scale", "lineWidth")
            elif t == "calendarGrid":
                st = el.get("style") or {}
                sc(st, "fontSize", "headerFontSize", "labelFontSize", lo=3)
    return out


class Command(BaseCommand):
    help = "Move desk calendars onto the A5 Portrait / A5 Landscape formats (idempotent)."

    @transaction.atomic
    def handle(self, *args, **opts):
        portrait = ProductFormat.objects.get(code="A5_PORTRAIT")
        landscape = ProductFormat.objects.get(code="A5_LANDSCAPE")

        # 1. Re-key A5 landscape data
        n_t = Template.objects.filter(format_code="DESK").update(format_code=landscape.code)
        for t in Template.objects.filter(format_code=landscape.code).select_related("current_version"):
            cur = t.current_version
            if cur and (cur.document.get("product", {}).get("formatCode") != landscape.code or cur.document.get("page", {}).get("bindingMm") is None):
                doc = copy.deepcopy(cur.document)  # versions are immutable: publish a new one
                doc["product"] = {**doc.get("product", {}), "formatCode": landscape.code}
                doc["page"] = {**doc["page"], **landscape.page_spec()}
                publish_version(t, doc, notes="Moved to the A5 Landscape format", allowed_fonts=cur.allowed_fonts, palette=cur.palette)
        n_d = 0
        for d in Design.objects.filter(document__product__formatCode="DESK"):
            d.document["product"]["formatCode"] = landscape.code
            d.document["page"] = {**d.document["page"], **landscape.page_spec()}
            d.save(update_fields=["document"])
            n_d += 1

        # 2. Variants: A5 Portrait + A5 Landscape on every desk product
        n_v = 0
        for slug in DESK_PRODUCTS:
            product = Product.objects.filter(slug=slug).first()
            if not product:
                continue
            existing = list(product.variants.all())
            land = next((v for v in existing if v.format_code in ("DESK", landscape.code)), None)
            ref = land or next((v for v in existing if v.is_active), None) or (existing[0] if existing else None)
            if ref is None:
                continue
            product.variants.exclude(format_code__in=[landscape.code, portrait.code, "DESK"]).update(is_active=False, is_default=False)
            for fmt, label, order in ((portrait, "A5 Portrait", 0), (landscape, "A5 Landscape", 1)):
                v = land if (fmt is landscape and land) else product.variants.filter(format=fmt).first()
                if v is None:
                    v = ProductVariant(product=product, sku=f"EF-{product.slug.upper()}-{fmt.code.replace('_', '-')}"[:60], price=ref.price,
                                       compare_at_price=ref.compare_at_price, cost_price=ref.cost_price, weight_grams=ref.weight_grams,
                                       paper_type=ref.paper_type)
                    n_v += 1
                v.format = fmt
                v.name = label
                v.sort_order = order
                v.is_active = True
                v.is_default = False
                v.save()
            product.variants.update(is_default=False)
            product.variants.filter(format=portrait).update(is_default=True)

        # 3. A5 Portrait templates from the matching A4 portrait designs (uniform scale 148/210)
        k = float(portrait.width_mm) / 210.0
        page = portrait.page_spec()
        n_p = 0
        a4_by_name = {t.name: t for t in Template.objects.filter(format_code="A4P", is_archived=False).select_related("current_version")}
        for land_t in Template.objects.filter(format_code=landscape.code, is_archived=False).prefetch_related("products"):
            src = a4_by_name.get(land_t.name)
            if not src or not src.current_version:
                continue
            base = land_t.slug[:-5] if land_t.slug.endswith("-desk") else land_t.slug
            slug = f"{base}-a5-portrait"[:120]
            if Template.objects.filter(slug=slug).exists():
                continue
            doc = scale_document(src.current_version.document, k, page, portrait.code)
            doc["meta"] = {**doc.get("meta", {}), "title": land_t.name}
            t = Template.objects.create(
                name=land_t.name, slug=slug, category=land_t.category, description=land_t.description, format_code=portrait.code,
                tags=land_t.tags, is_active=land_t.is_active, is_featured=land_t.is_featured, design_category=land_t.design_category,
                sort_order=land_t.sort_order, design_style=land_t.design_style, overview=land_t.overview, features=land_t.features,
                seo_title=land_t.seo_title, seo_description=land_t.seo_description,
            )
            t.products.set(land_t.products.all())
            publish_version(t, doc, notes="A5 portrait edition (scaled from the A4 portrait design)")
            n_p += 1

        self.stdout.write(self.style.SUCCESS(
            f"A5 rollout: {n_t} landscape templates re-keyed, {n_d} designs re-keyed, {n_v} variants added, {n_p} portrait templates created."))
