"""Pre-launch content pass.

* Placeholder testimonials ("Sample review … (placeholder)") are switched off — only genuine reviews may be shown.
* Homepage sections still carrying the original seed copy get the refined launch copy. Anything an admin has
  edited (title changed) is left alone.
* The three main collections become featured on the homepage (admins can change this per collection).
* Header navigation and footer columns are written to Site Settings so they are editable in the dashboard.
"""
from django.db import migrations

from apps.cms.content_defaults import DEFAULT_FOOTER_COLUMNS, DEFAULT_NAVIGATION, SECTION_COPY


def forwards(apps, schema_editor):
    Testimonial = apps.get_model("cms", "Testimonial")
    HomepageSection = apps.get_model("cms", "HomepageSection")
    SiteSettings = apps.get_model("cms", "SiteSettings")
    ProductCategory = apps.get_model("catalog", "ProductCategory")

    Testimonial.objects.filter(location__endswith="(placeholder)").update(is_active=False)

    for key, (old_title, fields) in SECTION_COPY.items():
        section = HomepageSection.objects.filter(key=key).first()
        if section is None or "".join(section.title.split()) != "".join(old_title.split()):
            continue
        for name, value in fields.items():
            setattr(section, name, value)
        section.save()

    ProductCategory.objects.filter(slug__in=["wall-calendars", "desk-calendars", "family-calendars"]).update(is_featured=True)

    for site in SiteSettings.objects.all():
        changed = []
        if not site.navigation:
            site.navigation = DEFAULT_NAVIGATION
            changed.append("navigation")
        if not site.footer_columns:
            site.footer_columns = DEFAULT_FOOTER_COLUMNS
            changed.append("footer_columns")
        if changed:
            site.save(update_fields=changed)


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0005_storefront_content_controls"),
        ("catalog", "0002_storefront_content_controls"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
