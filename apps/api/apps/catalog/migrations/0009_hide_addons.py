"""Launch: no cart extras (gift wrap, envelope, stand). Switched off, not deleted; re-enable in Admin > Add-ons."""
from django.db import migrations


def apply(apps, schema_editor):
    apps.get_model("catalog", "ProductAddOn").objects.update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0008_free_shipping_4_plus")]
    operations = [migrations.RunPython(apply, migrations.RunPython.noop)]
