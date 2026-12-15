import django.core.validators
from django.db import migrations, models


OLD = ("#182B3A", "#35434B", "#F7F7F3")
NEW = ("#0C0C0C", "#FC3B00", "#FFFFFF")
HEX = django.core.validators.RegexValidator("^#[0-9A-Fa-f]{6}$", "Use #RRGGBB")


def to_ink_ember_palette(apps, schema_editor):
    """Move installs still on the untouched EVERFOLD navy defaults to the ink & ember palette; custom colours are kept."""
    SiteSettings = apps.get_model("cms", "SiteSettings")
    for site in SiteSettings.objects.all():
        if (site.primary_color, site.accent_color, site.background_color) == OLD:
            site.primary_color, site.accent_color, site.background_color = NEW
            site.save(update_fields=["primary_color", "accent_color", "background_color"])


def back_to_navy(apps, schema_editor):
    SiteSettings = apps.get_model("cms", "SiteSettings")
    for site in SiteSettings.objects.all():
        if (site.primary_color, site.accent_color, site.background_color) == NEW:
            site.primary_color, site.accent_color, site.background_color = OLD
            site.save(update_fields=["primary_color", "accent_color", "background_color"])


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0009_seo_defaults"),
    ]

    operations = [
        migrations.RunPython(to_ink_ember_palette, back_to_navy),
        migrations.AlterField("sitesettings", "primary_color", models.CharField(default=NEW[0], max_length=7, validators=[HEX])),
        migrations.AlterField("sitesettings", "accent_color", models.CharField(default=NEW[1], max_length=7, validators=[HEX])),
        migrations.AlterField("sitesettings", "background_color", models.CharField(default=NEW[2], max_length=7, validators=[HEX])),
    ]
