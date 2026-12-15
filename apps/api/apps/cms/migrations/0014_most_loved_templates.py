"""Homepage "Our most-loved calendars": six chosen designs (template slugs, in order).

Fills only what is still empty, so an admin's own choices are kept.
"""
from django.db import migrations

SLUGS = [
    "everfold-golden-hours-a5-landscape",
    "everfold-little-chapters-a5-portrait",
    "everfold-twelve-months-of-us-a5-portrait",
    "love-story-a5-portrait",
    "modern-minimal-corner-inset-a5-portrait",
    "modern-minimal-corner-polaroid-a5-portrait",
]


def forwards(apps, schema_editor):
    Section = apps.get_model("cms", "HomepageSection")
    for section in Section.objects.filter(section_type="bestsellers"):
        data = dict(section.data or {})
        if not data.get("templates"):
            data["templates"] = SLUGS
            section.data = data
        if not section.subtitle:
            section.subtitle = "Six favourite designs, ready for your photos and dates."
        if not section.cta_label and not section.cta_href:
            section.cta_label, section.cta_href = "See all designs", "/templates"
        section.save()


class Migration(migrations.Migration):
    dependencies = [("cms", "0013_contact_topic")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
