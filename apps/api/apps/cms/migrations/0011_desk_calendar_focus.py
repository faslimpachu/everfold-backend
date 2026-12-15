from django.db import migrations


def forwards(apps, schema_editor):
    from apps.cms.content_defaults import DEFAULT_FOOTER_COLUMNS, DESK_FOCUS_COPY, OLD_SHOP_HREFS, SECTION_COPY

    Section = apps.get_model("cms", "HomepageSection")
    for (key, field), (old, new) in DESK_FOCUS_COPY.items():
        for section in Section.objects.filter(key=key):
            if getattr(section, field, None) == old:
                setattr(section, field, new)
                section.save(update_fields=[field])
    # the "how it works" steps live in data; replace them only if they are still the original wall-calendar copy
    for section in Section.objects.filter(key="how"):
        steps = (section.data or {}).get("steps") or []
        if steps and "wall" in (steps[0].get("body") or "").lower():
            section.data = {**section.data, "steps": SECTION_COPY["how"][1]["data"]["steps"]}
            section.save(update_fields=["data"])

    Site = apps.get_model("cms", "SiteSettings")
    shop = next(c for c in DEFAULT_FOOTER_COLUMNS if c["title"] == "Shop")
    for site in Site.objects.all():
        cols = site.footer_columns or []
        changed = False
        for col in cols:
            links = col.get("links") or []
            if any(l.get("href") in OLD_SHOP_HREFS for l in links):
                col["links"] = [*shop["links"], *[l for l in links if l.get("href") not in OLD_SHOP_HREFS and l.get("href") not in {x["href"] for x in shop["links"]}]]
                changed = True
        if changed:
            site.footer_columns = cols
            site.save(update_fields=["footer_columns"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0010_ink_ember_palette")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
