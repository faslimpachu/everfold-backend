"""The seller is not registered for GST, so the shop must not say that prices include it or offer GST invoices.

Replaces only the standard wording; text an admin has changed is left alone. The changed terms page gets a new version.
"""
import datetime

from django.db import migrations, models


def forwards(apps, schema_editor):
    apps.get_model("cms", "SiteSettings").objects.filter(price_note="Prices include GST", gstin="").update(price_note="")
    page = apps.get_model("cms", "CMSPage").objects.filter(slug="terms").first()
    old = "Prices are in Indian Rupees and include GST."
    if page and old in (page.body or ""):
        page.body = page.body.replace(old, "Prices are in Indian Rupees.")
        page.version = (page.version or 1) + 1
        page.effective_date = datetime.date.today()
        page.save(update_fields=["body", "version", "effective_date"])
    for product in apps.get_model("catalog", "Product").objects.all():
        if isinstance(product.highlights, list) and "GST invoice" in product.highlights:
            product.highlights = [h for h in product.highlights if h != "GST invoice"]
            product.save(update_fields=["highlights"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0017_google_sign_in_policies"), ("catalog", "0009_hide_addons")]
    operations = [
        migrations.AlterField(
            model_name="sitesettings", name="price_note",
            field=models.CharField(blank=True, default="", max_length=120,
                                   help_text="Shown in the footer and on invoices. Mention GST only when the business is registered"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
