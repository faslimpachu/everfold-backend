"""Which physical products a design template can be printed as.

One rule, used by the storefront, design creation, the cart and checkout:
  * a template's own product list, when the admin has set one, decides;
  * otherwise its category's product list decides;
  * a template with neither is not offered as any product (never "all products").
The product must also have an active variant in the template's exact format (size and orientation).
"""
from __future__ import annotations

from django.db.models import Q, QuerySet

# Default category -> product mapping, applied once by migration and to categories created by the
# collection loader. Admins change it per category (Admin > Template categories > Printed as).
AUDIENCE_PRODUCTS = {
    "family": ["family-desk-calendar"],
    "family-collection": ["family-desk-calendar"],
    "family-personal": ["family-desk-calendar"],
    "couples-collection": ["couple-desk-calendar"],
    "love": ["couple-desk-calendar"],
    "corporate": ["corporate-calendar"],
    "corporate-collection": ["corporate-calendar"],
    "corporate-professional": ["corporate-calendar"],
    "lifestyle-collection": ["desk-calendar"],
    "typography-collection": ["desk-calendar"],
    # audience-neutral design styles suit any personal calendar
    "luxury-editorial": ["couple-desk-calendar", "desk-calendar", "premium-desk-calendar"],
}
NEUTRAL_PRODUCTS = ["family-desk-calendar", "couple-desk-calendar", "desk-calendar"]
NEUTRAL_CATEGORIES = ["general", "minimal", "photo", "collage", "modern", "modern-minimal", "photography", "artistic", "botanical", "brutalist"]


def default_products_for(category_slug: str) -> list[str]:
    if category_slug in AUDIENCE_PRODUCTS:
        return AUDIENCE_PRODUCTS[category_slug]
    if category_slug in NEUTRAL_CATEGORIES:
        return NEUTRAL_PRODUCTS
    return []


def apply_default_mapping(TemplateCategory, Product, *, only_unset: bool = True) -> int:
    """Link categories to their default products. Returns how many categories changed."""
    changed = 0
    by_slug = {p.slug: p for p in Product.objects.all()}
    for cat in TemplateCategory.objects.all():
        if only_unset and cat.products.exists():
            continue
        wanted = [by_slug[s] for s in default_products_for(cat.slug) if s in by_slug]
        if wanted:
            cat.products.set(wanted)
            changed += 1
    return changed


def compatible_products(template) -> QuerySet:
    """Purchasable products (with an active variant in the template's format) this template can be printed as."""
    from apps.catalog.models import Product

    own = list(template.products.values_list("pk", flat=True))
    allowed = own or list(template.category.products.values_list("pk", flat=True))
    return (Product.objects.alive().filter(pk__in=allowed, is_active=True, category__is_active=True,
                                           variants__is_active=True, variants__format_code=template.format_code).distinct())


def is_compatible(template, product) -> bool:
    return compatible_products(template).filter(pk=product.pk).exists()


def templates_for_product_q(product) -> Q:
    """Filter for templates that can be printed as this product (same rule as compatible_products)."""
    return Q(products=product) | Q(products__isnull=True, category__products=product)
