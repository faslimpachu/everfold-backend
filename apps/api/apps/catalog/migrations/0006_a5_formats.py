from decimal import Decimal

from django.db import migrations

# Proposed production defaults — provisional until the printing partner confirms them.
PROVISIONAL_SPECS = {
    "confirmed": False,
    "paper": "250–300 GSM art card",
    "finish": "Premium matte",
    "binding": "Wire-O spiral",
    "bindingPosition": "top",
    "stand": "Triangular desk-calendar stand",
}

FORMATS = [
    {"code": "A5_PORTRAIT", "name": "A5 Portrait Desk Calendar", "slug": "a5-portrait", "orientation": "portrait",
     "width_mm": Decimal("148"), "height_mm": Decimal("210"), "sort_order": 0,
     "description": "A beautifully vertical canvas for your favourite portraits and personal moments."},
    {"code": "A5_LANDSCAPE", "name": "A5 Landscape Desk Calendar", "slug": "a5-landscape", "orientation": "landscape",
     "width_mm": Decimal("210"), "height_mm": Decimal("148"), "sort_order": 1,
     "description": "A wider canvas for family photographs, shared memories and meaningful stories."},
]


def create(apps, schema_editor):
    ProductFormat = apps.get_model("catalog", "ProductFormat")
    for f in FORMATS:
        ProductFormat.objects.get_or_create(code=f["code"], defaults={
            **f, "product_category": "desk_calendar", "dpi": 300, "bleed_mm": Decimal("3"), "safe_margin_mm": Decimal("5"),
            "binding_clearance_mm": Decimal("15"), "binding_position": "top", "default_page_count": 13,
            "supported_years": [2027], "production_specs": PROVISIONAL_SPECS, "is_active": True, "is_published": True,
        })


class Migration(migrations.Migration):
    dependencies = [("catalog", "0005_product_formats")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
