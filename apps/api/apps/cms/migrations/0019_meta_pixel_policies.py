"""The shop now uses the Meta Pixel, after cookie consent: say so in the privacy and cookie policies.

Replaces only these exact sentences, so wording an admin has changed is left alone. A changed page gets a new version.
"""
import datetime

from django.db import migrations

EDITS = {
    "privacy-policy": [
        ("- **Technical data:** IP address, device and browser type, and essential cookies, to keep you signed in, protect the website and prevent fraud.",
         "- **Technical data:** IP address, device and browser type, and essential cookies, to keep you signed in, protect the website and prevent fraud.\n- **Advertising data, only if you choose Allow in our cookie banner:** the Meta Pixel tells Meta (Facebook and Instagram) which pages you visit and when you view a calendar, add one to your basket, start checkout or buy, with the product and order value, along with your IP address, browser details and Meta's cookies. We use this to measure our ads and to show them to people likely to be interested. We never send Meta your photos, designs, name, email address, phone number or delivery address."),
        ("- **Our email provider**, to send you order updates, and **Meta (WhatsApp)** when you contact us on WhatsApp.",
         "- **Our email provider**, to send you order updates, and **Meta (WhatsApp)** when you contact us on WhatsApp.\n- **Meta (Facebook and Instagram)**, only if you allow advertising cookies: the advertising data described above. Meta also uses it under its own privacy policy. You can change your choice at any time with Cookie settings at the bottom of every page."),
        ("We use only essential cookies and browser storage. We do not use advertising or analytics cookies. See our [Cookie policy](/cookie-policy).",
         "We use essential cookies and browser storage. Advertising cookies (the Meta Pixel) are used only if you choose Allow in our cookie banner. See our [Cookie policy](/cookie-policy)."),
    ],
    "cookie-policy": [
        ("We use **only what is essential** for the website to work. We do not use advertising, analytics or tracking cookies, and we do not allow third parties to track you on our website.",
         "Essential cookies keep the website working. Advertising cookies from Meta are used **only if you choose Allow** in our cookie banner. Until then, the Meta Pixel is not loaded at all."),
        ("## Storage in your browser",
         "## Advertising cookies (only with your permission)\n- **_fbp** (Meta Pixel): lets Meta (Facebook and Instagram) measure visits and purchases that come from our ads, and show our ads to people likely to be interested. Lasts 90 days. Meta may also read its own cookies if you use Facebook or Instagram in the same browser.\n\nThe Pixel shares the pages you visit and shop events (viewing a calendar, adding to your basket, starting checkout, buying, with the product and order value). It never shares your photos, designs, name, email address, phone number or address.\n\n## Storage in your browser"),
        ("- **Editor preferences:** settings such as guides, recently used elements and whether you have seen the editor tour.",
         "- **Editor preferences:** settings such as guides, recently used elements and whether you have seen the editor tour.\n- **Cookie choice:** whether you chose Allow or No thanks in the cookie banner."),
        ("You can block or delete cookies in your browser settings. Because all our cookies are essential, blocking them means you will not be able to sign in, keep a basket or check out.",
         "You can change your choice at any time with **Cookie settings** at the bottom of every page. Choosing No thanks stops the Meta Pixel from loading on your next page. You can also block or delete cookies in your browser settings. Blocking essential cookies means you will not be able to sign in, keep a basket or check out."),
        ("If we ever add non-essential cookies, such as analytics, we will update this policy and ask for your consent before using them.",
         "If we add other non-essential cookies, such as analytics, we will update this policy and ask for your consent before using them."),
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
            if new not in body:
                body = body.replace(old, new)
        if body != page.body:
            page.body = body
            page.version = (page.version or 1) + 1
            page.effective_date = datetime.date.today()
            page.save(update_fields=["body", "version", "effective_date"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0018_no_gst_claims")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
