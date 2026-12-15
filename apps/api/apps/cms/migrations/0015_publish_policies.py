"""Seller details for the policy pages, and the first published (non-draft) policy texts.

Publishes apps/cms/policies/*.md only on pages whose live text is still a placeholder or a draft, so a policy
an admin has already written and published is never replaced. Adds the cookie policy and grievance links to the
footer's Policies column when they are missing.
"""
import datetime
from pathlib import Path

from django.db import migrations, models

TITLES = {
    "terms": "Terms and conditions",
    "privacy-policy": "Privacy policy",
    "shipping-policy": "Shipping and delivery policy",
    "refund-policy": "Cancellation and refund policy",
    "cookie-policy": "Cookie policy",
    "photo-guidelines": "Photo guidelines",
    "grievance-redressal": "Grievance redressal",
}
DIR = Path(__file__).resolve().parents[1] / "policies"
NEW_FOOTER_LINKS = [{"label": "Cookie policy", "href": "/cookie-policy"}, {"label": "Grievance redressal", "href": "/grievance-redressal"}]


def _is_placeholder(body: str) -> bool:
    text = (body or "").strip()
    return not text or text.startswith("**Draft") or text.startswith("> **Draft") or text == "This page is being prepared."


def publish(apps, schema_editor):
    CMSPage = apps.get_model("cms", "CMSPage")
    SiteSettings = apps.get_model("cms", "SiteSettings")
    today = datetime.date.today()
    for slug, title in TITLES.items():
        path = DIR / f"{slug}.md"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8").strip() + "\n"
        page = CMSPage.objects.filter(slug=slug).first()
        if page is None:
            CMSPage.objects.create(slug=slug, title=title, body=text, is_published=True, is_policy=True, version=1, effective_date=today)
            continue
        if not _is_placeholder(page.body):
            continue
        was_live = page.is_published
        page.title = title
        page.body = text
        page.draft_body = ""
        page.review_notes = ""
        page.is_published = True
        page.is_policy = True
        # a page customers could already see gets a new version (orders record which one they accepted)
        page.version = (page.version or 1) + 1 if was_live else 1
        page.effective_date = today
        page.save()
    for site in SiteSettings.objects.all():
        columns = site.footer_columns or []
        for col in columns:
            if isinstance(col, dict) and col.get("title") == "Policies":
                hrefs = {link.get("href") for link in col.get("links", [])}
                col.setdefault("links", []).extend(link for link in NEW_FOOTER_LINKS if link["href"] not in hrefs)
        site.footer_columns = columns
        site.save(update_fields=["footer_columns"])


class Migration(migrations.Migration):
    dependencies = [("cms", "0014_most_loved_templates")]

    operations = [
        migrations.AddField("sitesettings", "legal_name", models.CharField(blank=True, help_text="Registered business name, e.g. the proprietorship, LLP or company that sells", max_length=160)),
        migrations.AddField("sitesettings", "grievance_officer_name", models.CharField(blank=True, max_length=120)),
        migrations.AddField("sitesettings", "grievance_officer_email", models.EmailField(blank=True, help_text="Leave blank to use the support email", max_length=254)),
        migrations.RunPython(publish, migrations.RunPython.noop),
    ]
