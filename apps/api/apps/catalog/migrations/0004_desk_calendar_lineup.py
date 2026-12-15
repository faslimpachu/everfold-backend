from django.db import migrations


def forwards(apps, schema_editor):
    from apps.catalog.desk_lineup import apply

    apply(apps.get_model("catalog", "ProductCategory"), apps.get_model("catalog", "Product"), apps.get_model("catalog", "ProductVariant"),
          apps.get_model("design_templates", "Template"), apps.get_model("design_templates", "TemplateCategory"))


class Migration(migrations.Migration):
    dependencies = [("catalog", "0003_desk_collections_and_product_content"), ("design_templates", "0005_template_detail_page")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
