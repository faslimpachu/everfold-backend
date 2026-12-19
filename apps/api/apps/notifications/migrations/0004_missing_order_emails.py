"""Emails for "out for delivery" and "order cancelled", which existed only for WhatsApp.

They copy the shop's own dispatch email, so they keep its design. Also corrects the standard plain-text wording: every
email opened with "We've received your payment", even a cancellation. Wording edited by an admin is left alone.
A fresh database has no templates yet: seed_dev / import_store create them all.
"""
from django.db import migrations

OLD_OPEN = ("{% if payment_id %}We've received your payment for order {{ order_number }}."
            "{% else %}Update on your order {{ order_number }}.{% endif %}")
# two versions of the standard sign-off are in use
OLD_CLOSES = ("What's next: {{ next_steps }}: {{ brand_name }}", "What's next: {{ next_steps }}\n\n- {{ brand_name }}")
MISSING = {
    "out_for_delivery": "Order {{ order_number }} is out for delivery",
    "order_cancelled": "Order {{ order_number }} cancelled",
}


def forwards(apps, schema_editor):
    Template = apps.get_model("notifications", "NotificationTemplate")
    emails = Template.objects.filter(channel="email")
    for t in emails:
        if OLD_OPEN not in t.body_text:
            continue
        text = t.body_text.replace(OLD_OPEN, "{{ next_steps }}")
        for old in OLD_CLOSES:
            text = text.replace(old, "{{ brand_name }}")
        t.body_text = text
        t.save(update_fields=["body_text"])
    source = emails.filter(code="order_dispatched").first()
    if source is None:
        return
    for code, subject in MISSING.items():
        Template.objects.get_or_create(code=code, channel="email", defaults={
            "name": f"{code} (email)", "subject": subject, "body_text": source.body_text, "body_html": source.body_html})


class Migration(migrations.Migration):
    dependencies = [("notifications", "0003_whatsapp_order_templates")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
