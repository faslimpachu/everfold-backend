"""Free delivery on orders of more than 3 calendars (4+); smaller orders keep the flat ₹60. Editable in Admin > Shipping rates."""
from decimal import Decimal

from django.db import migrations


def apply(apps, schema_editor):
    Variant = apps.get_model("catalog", "ProductVariant")
    Rate = apps.get_model("shipping", "ShippingRate")
    if not Variant.objects.filter(product__kind="calendar").exists():
        return  # fresh database (e.g. tests): no store data
    Rate.objects.update_or_create(
        name="Free delivery (4+ calendars)",
        defaults={"rate": Decimal("0"), "min_items": 4, "states": [], "min_subtotal": Decimal("0"), "max_subtotal": None, "priority": 200, "is_active": True},
    )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0007_launch_pricing"), ("shipping", "0002_min_items")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
