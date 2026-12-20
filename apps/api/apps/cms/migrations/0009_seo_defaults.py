"""Default search titles/descriptions for launch. Only blank fields are filled — admin edits always win.

Titles stay under ~60 characters before the " | Everfold" suffix; descriptions ~150–160 characters.
Location wording describes where we deliver (true for an online store shipping across India); the business's
own city is only used once it is entered in Settings (structured data, footer).
"""
from django.db import migrations

SITE = {
    "seo_title": "Personalised Photo Calendars Online",
    "seo_description": "Create a personalised photo calendar with your favourite pictures, birthdays and anniversaries. "
                       "Desk calendars for family, couples and work, delivered across India.",
}

PAGES = {
    "about": ("About Us — Personalised Calendars Made to Order",
              "Everfold turns your photographs and family dates into calendars worth keeping. Learn how we design, print and deliver every order."),
    "how-it-works": ("How to Make a Personalised Photo Calendar",
                     "Choose a design, upload your photos, add birthdays and anniversaries, then preview all 13 pages before you order. Here is how it works."),
    "contact": ("Contact Us",
                "Questions about your calendar, an order or bulk corporate calendars? Get in touch with the Everfold team."),
    "shipping-policy": ("Shipping Policy",
                        "Delivery times, shipping charges and tracking for personalised calendars delivered across India."),
    "refund-policy": ("Cancellation & Refund Policy",
                      "When you can cancel a personalised calendar order, how refunds work and what happens if a print arrives damaged."),
    "privacy-policy": ("Privacy Policy",
                       "How Everfold stores and protects your photos and personal details, and how long we keep them."),
    "terms": ("Terms and Conditions", "The terms that apply when you design and order a personalised calendar from Everfold."),
}

CATEGORIES = {
    "wall-calendars": ("Personalised Wall Calendars with Your Photos",
                       "Custom photo wall calendars with your pictures, birthdays and festivals on every month. Designed online, delivered across Kerala and India."),
    "desk-calendars": ("Personalised Desk Calendars",
                       "A custom photo desk calendar for your workspace — your pictures and important dates on a sturdy easel stand. Delivered across India."),
    "family-calendars": ("Family Photo Calendars with Birthdays",
                         "Make a family calendar with photos, everyone's birthdays and anniversaries marked on the right day. A thoughtful personalised gift."),
    "corporate-calendars": ("Corporate & Branded Calendars",
                            "Branded calendars with your logo, colours and company dates for your team and clients. Bulk orders across India."),
}


def forwards(apps, schema_editor):
    SiteSettings = apps.get_model("cms", "SiteSettings")
    for site in SiteSettings.objects.all():
        changed = [k for k, v in SITE.items() if not getattr(site, k)]
        for k in changed:
            setattr(site, k, SITE[k])
        if changed:
            site.save(update_fields=changed)
    CMSPage = apps.get_model("cms", "CMSPage")
    for slug, (title, desc) in PAGES.items():
        page = CMSPage.objects.filter(slug=slug).first()
        if page:
            page.seo_title = page.seo_title or title
            page.seo_description = page.seo_description or desc
            page.save(update_fields=["seo_title", "seo_description"])
    ProductCategory = apps.get_model("catalog", "ProductCategory")
    for slug, (title, desc) in CATEGORIES.items():
        cat = ProductCategory.objects.filter(slug=slug).first()
        if cat:
            cat.seo_title = cat.seo_title or title
            cat.seo_description = cat.seo_description or desc
            cat.save(update_fields=["seo_title", "seo_description"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0008_clear_placeholder_details"), ("catalog", "0002_storefront_content_controls")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
