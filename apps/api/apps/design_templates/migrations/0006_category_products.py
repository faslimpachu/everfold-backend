from django.db import migrations, models


def link_defaults(apps, schema_editor):
    from apps.design_templates.compat import apply_default_mapping

    apply_default_mapping(apps.get_model("design_templates", "TemplateCategory"), apps.get_model("catalog", "Product"))


class Migration(migrations.Migration):
    dependencies = [
        ("design_templates", "0005_template_detail_page"),
        ("catalog", "0006_a5_formats"),
    ]

    operations = [
        migrations.AddField(
            model_name="templatecategory",
            name="products",
            field=models.ManyToManyField(blank=True, related_name="template_categories", to="catalog.product",
                                         help_text="Products the designs in this category can be printed as (a template's own list, when set, wins)"),
        ),
        migrations.RunPython(link_defaults, migrations.RunPython.noop),
    ]
