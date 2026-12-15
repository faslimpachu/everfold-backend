"""Search titles and descriptions for the pages published in 0015 that had none. Only fills empty fields."""
from django.db import migrations

SEO = {
    "cookie-policy": ("Cookie Policy",
                      "The few cookies Everfold uses to keep you signed in, hold your basket and protect checkout, and how to control them."),
    "photo-guidelines": ("Photo Guidelines for Printed Calendars",
                         "How to choose photos that print sharp on your calendar: originals over screenshots, safe edges, dark and bright shots, and what we can't print."),
    "grievance-redressal": ("Grievance Redressal",
                            "How to raise a complaint with Everfold, who our grievance officer is, and how quickly we acknowledge and resolve it."),
}


def forwards(apps, schema_editor):
    Page = apps.get_model("cms", "CMSPage")
    for slug, (title, description) in SEO.items():
        page = Page.objects.filter(slug=slug).first()
        if not page:
            continue
        changed = []
        if not page.seo_title:
            page.seo_title, changed = title, [*changed, "seo_title"]
        if not page.seo_description:
            page.seo_description, changed = description, [*changed, "seo_description"]
        if changed:
            page.save(update_fields=changed)


class Migration(migrations.Migration):
    dependencies = [("cms", "0015_publish_policies")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
