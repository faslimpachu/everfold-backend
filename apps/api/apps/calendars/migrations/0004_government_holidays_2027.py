from django.db import migrations


def load_2027(apps, schema_editor):
    from apps.calendars.data.holidays_2027 import load

    load(apps.get_model("calendars", "HolidaySet"), apps.get_model("calendars", "Holiday"))


class Migration(migrations.Migration):
    dependencies = [("calendars", "0003_holiday_styles_and_display")]
    operations = [migrations.RunPython(load_2027, migrations.RunPython.noop)]
