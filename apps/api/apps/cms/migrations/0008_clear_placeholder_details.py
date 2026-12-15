"""Launch hygiene: never show placeholder business details, and don't repeat the newsletter signup.

* support@example.com (an old dev seed value) is cleared — the real address is entered in Settings.
* The homepage newsletter section is hidden by default because the footer already carries the signup
  (admins can switch it back on in Content → Homepage sections).
"""
from django.db import migrations


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("cms", "SiteSettings")
    SiteSettings.objects.filter(support_email="support@example.com").update(support_email="")
    HomepageSection = apps.get_model("cms", "HomepageSection")
    HomepageSection.objects.filter(key="newsletter", section_type="newsletter").update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [("cms", "0007_final_cta_section")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
