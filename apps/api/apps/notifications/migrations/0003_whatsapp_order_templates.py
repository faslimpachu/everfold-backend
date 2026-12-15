"""Make sure every database has an active WhatsApp row for each order message.

Before this, the rows came only from the dev seed or an imported store export, so a fresh production
database would have skipped every WhatsApp update ("No active template for this channel").
Existing rows are left exactly as they are (admins may have edited them).
"""
from django.db import migrations

# Template name in Meta == code. Body variables in order; must match apps/notifications/whatsapp_templates.py.
WHATSAPP = {
    "order_confirmation": ["customer_name", "order_number", "payment_id", "total", "tracking_url"],
    "payment_confirmation": ["customer_name", "order_number", "payment_id", "total"],
    "production_started": ["customer_name", "order_number", "tracking_url"],
    "order_dispatched": ["customer_name", "order_number", "courier", "awb", "tracking_url"],
    "out_for_delivery": ["customer_name", "order_number", "courier", "tracking_url"],
    "order_delivered": ["customer_name", "order_number"],
    "refund_update": ["customer_name", "order_number", "total"],
    "order_cancelled": ["customer_name", "order_number", "total"],
}


def add_templates(apps, schema_editor):
    NotificationTemplate = apps.get_model("notifications", "NotificationTemplate")
    for code, params in WHATSAPP.items():
        NotificationTemplate.objects.get_or_create(code=code, channel="whatsapp", defaults={
            "name": f"{code} (WhatsApp)", "body_text": "WhatsApp messages use the approved template named below.",
            "whatsapp_template_name": code, "whatsapp_language": "en", "whatsapp_params": params, "is_active": True})


class Migration(migrations.Migration):
    dependencies = [("notifications", "0002_alter_notification_template_code_and_more")]
    operations = [migrations.RunPython(add_templates, migrations.RunPython.noop)]
