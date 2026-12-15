"""Launch pricing: every desk calendar ₹449 (was ₹799, shown struck through) + ₹60 flat shipping per order.
Prices stay editable in Admin > Products > Variants and Admin > Shipping rates afterwards."""
from decimal import Decimal

from django.db import migrations

PRICE, WAS, SHIPPING = Decimal("449.00"), Decimal("799.00"), Decimal("60.00")


def apply(apps, schema_editor):
    Variant = apps.get_model("catalog", "ProductVariant")
    Rate = apps.get_model("shipping", "ShippingRate")
    variants = Variant.objects.filter(product__kind="calendar")
    if not variants.exists():
        return  # fresh database (e.g. tests): no store data to reprice
    variants.update(price=PRICE, compare_at_price=WAS)
    # one flat rate for every order; older bands (incl. "free above ₹999") are switched off, not deleted
    Rate.objects.update(is_active=False)
    flat, _ = Rate.objects.get_or_create(name="Standard delivery", defaults={"rate": SHIPPING})
    flat.rate, flat.states, flat.min_subtotal, flat.max_subtotal, flat.priority, flat.is_active = SHIPPING, [], Decimal("0"), None, 100, True
    flat.save()


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0006_a5_formats"),
        ("shipping", "0001_initial"),
    ]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
