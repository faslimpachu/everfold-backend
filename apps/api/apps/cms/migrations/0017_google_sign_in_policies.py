"""Customers now sign in with Google and get order updates by email: say so in the published policies.

Replaces only these exact sentences, so wording an admin has changed is left alone. A changed page gets a new version.
"""
import datetime

from django.db import migrations

EDITS = {
    "privacy-policy": [
        ("- **Mobile number:** to sign you in with a one-time code, and to send order updates on WhatsApp.",
         "- **Google account details:** if you choose Continue with Google, Google gives us your name, email address, profile picture link and a Google account ID. We use your name, email address and account ID to create your account and sign you in, and do not store the picture. We never see your Google password or get access to your Gmail, contacts or files.\n- **Mobile number:** for your order and delivery."),
        ("- **Name and email address:** for your order, invoice and customer support. Email is optional.",
         "- **Name and email address:** for your account, order, invoice, order updates and customer support."),
        ("- **Meta (WhatsApp Business Platform)**, to send sign-in codes and order updates on WhatsApp, and our email provider when we email you.",
         "- **Google**, when you choose Continue with Google to sign in.\n- **Our email provider**, to send you order updates, and **Meta (WhatsApp)** when you contact us on WhatsApp."),
        ("sign-in codes instead of passwords",
         "Google sign-in instead of passwords for customers"),
    ],
    "terms": [
        ("You sign in with your Indian mobile number and a one-time code sent on WhatsApp. There is no password. You are responsible for activity on your account, so keep your phone secure and tell us",
         "You sign in with your Google account, so there is no separate password to remember. You are responsible for activity on your account, so keep your Google account secure and tell us"),
        ("We then send your confirmation on WhatsApp to the mobile number you signed in with.",
         "We then send your confirmation to the email address on your order."),
    ],
    "shipping-policy": [
        ("We send updates on WhatsApp to the mobile number you signed in with:",
         "We send updates to the email address on your order:"),
    ],
    "refund-policy": [
        ("We confirm on WhatsApp when your refund has been issued.",
         "We confirm by email when your refund has been issued."),
    ],
}


def forwards(apps, schema_editor):
    Page = apps.get_model("cms", "CMSPage")
    for slug, edits in EDITS.items():
        page = Page.objects.filter(slug=slug).first()
        if not page:
            continue
        body = page.body or ""
        for old, new in edits:
            body = body.replace(old, new)
        if body != page.body:
            page.body = body
            page.version = (page.version or 1) + 1
            page.effective_date = datetime.date.today()
            page.save(update_fields=["body", "version", "effective_date"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0016_policy_seo")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
