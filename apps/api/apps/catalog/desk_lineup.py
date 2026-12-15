"""
EVERFOLD launch line-up: personalised desk calendars only. Shared by the data migration and the dev seed.
Wall-calendar products and collections are hidden (is_active=False), never deleted.
"""
from __future__ import annotations


COLLECTIONS = [
    ("family-desk-calendars", "Family Desk Calendars", "Your family on every month",
     "Family photographs, birthdays, anniversaries and the occasions that matter, with multi-photo layouts made for a full year of memories."),
    ("couple-desk-calendars", "Couple Desk Calendars", "A year of the two of you",
     "Your photographs, anniversary highlights and relationship milestones, set in romantic, minimal and elegant layouts."),
    ("personal-desk-calendars", "Personal Desk Calendars", "Made for your own desk",
     "Your own photographs, personal milestones and everyday memories in minimal editorial layouts."),
    ("corporate-desk-calendars", "Corporate Desk Calendars", "Your brand on every desk",
     "Company branding, logo placement, corporate colours and business information, with employee and company events on the right days."),
    ("premium-gift-desk-calendars", "Premium Gift Collection", "A gift that lasts all year",
     "Personalised desk calendars for birthdays, anniversaries and special occasions, finished and packed to be given."),
]
HIDDEN_CATEGORIES = ["wall-calendars", "family-calendars", "corporate-calendars"]
HIDDEN_PRODUCTS = ["classic-wall-calendar", "premium-wall-calendar", "family-photo-calendar"]

CUSTOMIZE = ["Your photographs on every month", "Special dates with their names printed", "Birthday and anniversary reminders",
             "Custom messages", "Calendar layout", "Typography", "Colours, where the design supports them",
             "Indian and Kerala government holidays"]

# slug: (name, type, primary collection, extra collections, tagline, highlights, template category for preview + compatibility)
PRODUCTS = {
    "family-desk-calendar": ("Family Desk Calendar", "family_desk", "family-desk-calendars", ["premium-gift-desk-calendars"],
                             "Every birthday and family photo, on the desk all year",
                             ["Multi-photo family layouts", "Birthdays and anniversaries printed by name", "Kraft board easel", "Preview all 13 pages"],
                             "family-personal"),
    "couple-desk-calendar": ("Couple Desk Calendar", "couple_desk", "couple-desk-calendars", ["premium-gift-desk-calendars"],
                             "Your story, one month at a time",
                             ["Romantic and minimal layouts", "Anniversary and milestone dates", "Kraft board easel", "Preview all 13 pages"],
                             "luxury-editorial"),
    "desk-calendar": ("Personal Desk Calendar", "personal_desk", "personal-desk-calendars", [],
                      "Your photos and milestones in a clean editorial layout", None, "modern-minimal"),
    "corporate-calendar": ("Corporate Desk Calendar", "corporate_desk", "corporate-desk-calendars", [],
                           "Your logo, colours and company dates on every desk", None, "corporate-professional"),
    "premium-desk-calendar": ("Premium Desk Calendar", "gift_desk", "premium-gift-desk-calendars", ["family-desk-calendars", "couple-desk-calendars"],
                              "Larger photos, a solid wood stand and a gift box", None, "photography"),
}

STYLE_BY_CATEGORY = {
    "modern-minimal": "minimal", "minimal": "minimal", "modern": "minimal", "luxury-editorial": "editorial",
    "family-personal": "family", "family": "family", "collage": "family", "photography": "photographic", "photo": "photographic",
    "artistic": "artistic", "brutalist": "artistic", "botanical": "botanical", "corporate-professional": "corporate",
    "corporate": "corporate", "love": "romantic",
}
STYLE_OVERVIEW = {
    "minimal": "Minimal and modern: generous white space, a quiet sans-serif date grid and one strong photograph per month.",
    "editorial": "Elegant editorial: magazine-style typography, refined proportions and photographs framed like a printed spread.",
    "family": "Family-focused: room for several photographs a month and clear space for birthdays and family occasions.",
    "photographic": "Photo-led: your photograph takes the stage, with a compact date grid that never competes with it.",
    "artistic": "Artistic and geometric: bold shapes, confident colour and graphic layouts that feel designed, not templated.",
    "botanical": "Botanical and natural: soft organic tones and calm layouts that let landscapes and gardens breathe.",
    "corporate": "Corporate and professional: structured grids, space for your logo and colours, and clear business typography.",
    "romantic": "Romantic and personal: softer typography and intimate layouts made for couples and anniversaries.",
}


def apply(ProductCategory, Product, ProductVariant, Template, TemplateCategory) -> None:
    cats = {}
    for i, (slug, name, tagline, desc) in enumerate(COLLECTIONS):
        cat, created = ProductCategory.objects.get_or_create(slug=slug, defaults={"name": name, "description": desc, "tagline": tagline,
                                                                                   "sort_order": i, "is_featured": True, "is_active": True})
        cats[slug] = cat
    ProductCategory.objects.filter(slug__in=HIDDEN_CATEGORIES).update(is_active=False, is_featured=False)
    desk = ProductCategory.objects.filter(slug="desk-calendars").first()
    if desk:
        desk.is_featured = False
        desk.sort_order = 10
        desk.save()
    Product.objects.filter(slug__in=HIDDEN_PRODUCTS).update(is_active=False, is_featured=False, is_bestseller=False, is_gift_pick=False)

    # wall-size variants of desk products are switched off (the corporate calendar had an A4 wall option)
    ProductVariant.objects.exclude(format_code__in=["DESK", "DESK_L"]).filter(product__slug__in=list(PRODUCTS)).update(is_active=False, is_default=False)

    base_desk = {v.format_code: v for v in ProductVariant.objects.filter(product__slug__in=["desk-calendar", "premium-desk-calendar"])}
    templates_by_cat = {}
    for t in Template.objects.filter(format_code__in=["DESK", "DESK_L"], is_active=True, is_archived=False).select_related("category"):
        templates_by_cat.setdefault(t.category.slug, []).append(t)

    for order, (slug, (name, ptype, primary, extra, tagline, highlights, tcat)) in enumerate(PRODUCTS.items()):
        product = Product.objects.filter(slug=slug).first()
        if product is None:
            template_product = Product.objects.filter(slug="desk-calendar").first()
            if template_product is None or not base_desk:
                continue
            product = Product.objects.create(
                slug=slug, name=name, product_type=ptype, category=cats[primary], tagline=tagline,
                description=f"{tagline}. Design every month with your own photos and important dates, preview the full year, "
                            f"and we'll print it on {template_product.paper_type}.",
                highlights=highlights or [], paper_type=template_product.paper_type, binding_type=template_product.binding_type,
                page_count=template_product.page_count, production_days_min=template_product.production_days_min,
                production_days_max=template_product.production_days_max, availability=template_product.availability,
                is_featured=True, sort_order=order,
                seo_title=f"{name} 2027: personalised with your photos"[:70],
                seo_description=f"Create a personalised 2027 {name.lower()} with your photos and important dates. Printed in India."[:170],
            )
            for j, code in enumerate(["DESK"]):  # same A5 easel as the Personal Desk Calendar
                src = base_desk.get(code)
                if not src:
                    continue
                ProductVariant.objects.get_or_create(
                    sku=f"EF-{ptype.upper().replace('_', '-')}-{code}",
                    defaults={"product": product, "name": src.name, "format_code": code, "width_mm": src.width_mm, "height_mm": src.height_mm,
                              "bleed_mm": src.bleed_mm, "safe_margin_mm": src.safe_margin_mm, "dpi": src.dpi, "paper_type": src.paper_type,
                              "price": src.price, "compare_at_price": src.compare_at_price, "cost_price": src.cost_price,
                              "weight_grams": src.weight_grams, "is_default": j == 0, "sort_order": j},
                )
        else:
            product.name = name
            product.product_type = ptype
            product.category = cats[primary]
            product.tagline = tagline
            if highlights:
                product.highlights = highlights
            product.is_active = True
            product.sort_order = order
            product.save()
            variants = list(product.variants.filter(is_active=True))
            if variants and not any(v.is_default for v in variants):
                v = sorted(variants, key=lambda v: v.price)[0]
                v.is_default = True
                v.save()
        product.collections.set([cats[c] for c in extra])
        if not product.customization_options:
            product.customization_options = CUSTOMIZE
        if not product.specifications:
            # only facts the catalogue already holds; admins add stand material, packaging, print quality …
            specs = [{"label": "Pages", "value": f"{product.page_count} (cover + 12 months)"}]
            for v in product.variants.filter(is_active=True).order_by("sort_order"):
                orient = "Landscape" if v.width_mm > v.height_mm else "Portrait"
                specs.append({"label": f"Size: {v.name}", "value": f"{v.width_mm.normalize():f} × {v.height_mm.normalize():f} mm, {orient.lower()}"})
            if product.binding_type:
                specs.append({"label": "Binding", "value": product.binding_type})
            if product.paper_type:
                specs.append({"label": "Paper", "value": product.paper_type})
            product.specifications = specs
        pool = templates_by_cat.get(tcat) or []
        fmt = product.variants.filter(is_active=True, is_default=True).values_list("format_code", flat=True).first() or "DESK"
        preview = next((t for t in pool if t.format_code == fmt), pool[0] if pool else None)
        if preview and product.preview_template_id is None:
            product.preview_template = preview
        product.save()

    for t in Template.objects.filter(format_code__in=["DESK", "DESK_L"]).select_related("category"):
        changed = False
        style = STYLE_BY_CATEGORY.get(t.category.slug, "")
        if style and not t.design_style:
            t.design_style = style
            changed = True
        if style and not t.overview:
            t.overview = STYLE_OVERVIEW[style]
            changed = True
        if changed:
            t.save(update_fields=["design_style", "overview"])
