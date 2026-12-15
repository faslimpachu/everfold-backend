import django.core.validators
from django.db import migrations, models

HEX = django.core.validators.RegexValidator("^#[0-9A-Fa-f]{6}$", "Use #RRGGBB")
NEW = ("#0E1525", "#2F5BEA", "#FFFFFF")
# Palettes shipped earlier. Installs still on one of them have never been customised, so they move to the new default.
OLD_DEFAULTS = [("#2B2620", "#C0643C", "#FBF7F0"), ("#2A211B", "#8C5A2B", "#F7F3EC")]


def upgrade(apps, schema_editor):
    SiteSettings = apps.get_model("cms", "SiteSettings")
    for site in SiteSettings.objects.all():
        if (site.primary_color, site.accent_color, site.background_color) in OLD_DEFAULTS:
            site.primary_color, site.accent_color, site.background_color = NEW
            site.save(update_fields=["primary_color", "accent_color", "background_color"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0002_quiet_luxury_palette")]

    operations = [
        migrations.AlterField("sitesettings", "primary_color", models.CharField(default=NEW[0], max_length=7, validators=[HEX])),
        migrations.AlterField("sitesettings", "accent_color", models.CharField(default=NEW[1], max_length=7, validators=[HEX])),
        migrations.AlterField("sitesettings", "background_color", models.CharField(default=NEW[2], max_length=7, validators=[HEX])),
        migrations.RunPython(upgrade, migrations.RunPython.noop),
    ]
