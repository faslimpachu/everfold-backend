"""Highlighted designs ("Editor's picks"), in the owner's order. Featured = exactly this list; order via sort_order.
Re-curate any time in Admin > Templates (Feature / Unfeature)."""
from django.db import migrations
from django.db.models import F

PICKS = [
    'Golden Hours',
    'Twelve Months of Us',
    'Little Chapters',
    'Still · Full bleed',
    'Modern Overlay',
    'Love Story',
    'Plain · Framed',
    'Clean · Polaroid',
    'Atelier · Polaroid',
    'Salon · Trio',
    'Hearth · Film strip',
    'Together · Grid of four',
    'Frame · Arch',
    'Darkroom · Polaroid',
    'Archive · Duo',
    'Film · Overlap',
    'Gallery · Duo',
    'Studio · Overlap',
    'Canvas · Trio',
    'Palette · Film strip',
    'Gesture · Grid of four',
    'Muse · Mosaic',
    'Fern · Mosaic',
    'Grove · Framed',
    'Meadow · Arch',
    'Summit · Trio',
    'Minimal Cream',
    'Corporate Clean',
]


def apply(apps, schema_editor):
    Template = apps.get_model("design_templates", "Template")
    if not Template.objects.filter(name__in=PICKS).exists():
        return  # fresh database (e.g. tests)
    others = Template.objects.exclude(name__in=PICKS)
    others.update(is_featured=False, sort_order=F("sort_order") + 100)  # keeps their relative order, after the picks
    for i, name in enumerate(PICKS):
        Template.objects.filter(name=name).update(is_featured=True, sort_order=i)


class Migration(migrations.Migration):
    dependencies = [("design_templates", "0006_category_products")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
