"""Load the policy texts (apps/cms/policies/*.md) as DRAFTS of the policy pages, for example after editing them.

The live text customers see is never changed here: staff preview each draft in Admin > Pages & policies and
publish it (which bumps the version and sets the effective date). Seller details ({{legal_name}} and the like)
are filled from Site settings when a page is served; any still missing are listed in the review notes.
Pages that do not exist yet are created unpublished. Existing drafts are kept unless --force is given.
"""
from __future__ import annotations

import re
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.cms.models import CMSPage
from apps.cms.policy_text import policy_details_missing

POLICIES = {
    "terms": "Terms and conditions",
    "refund-policy": "Cancellation and refund policy",
    "privacy-policy": "Privacy policy",
    "shipping-policy": "Shipping and delivery policy",
    "cookie-policy": "Cookie policy",
    "photo-guidelines": "Photo guidelines",
    "grievance-redressal": "Grievance redressal",
}
DIR = Path(__file__).resolve().parents[2] / "policies"
CONFIRM = re.compile(r"\[To confirm[^\]]*\]|\[Owner action[^\]]*\]")


class Command(BaseCommand):
    help = "Load policy drafts for review (never changes the published text)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Replace drafts that already exist")

    def handle(self, *args, **opts):
        for slug, title in POLICIES.items():
            text = (DIR / f"{slug}.md").read_text(encoding="utf-8").strip() + "\n"
            open_items = sorted(set(m.group(0) for m in CONFIRM.finditer(text)))
            if "{{" in text:
                open_items += [f"Site settings: {label}" for label in policy_details_missing()]
            page, created = CMSPage.objects.get_or_create(
                slug=slug, defaults={"title": title, "body": "This page is being prepared.", "is_published": False, "is_policy": True})
            page.is_policy = True
            if created or opts["force"] or not page.draft_body.strip():
                page.draft_body = text
                page.review_notes = ("Before publishing, confirm or complete:\n" + "\n".join(f"- {i}" for i in open_items)) if open_items else ""
            page.save()
            self.stdout.write(f"{'created' if created else 'updated'} {slug}: {len(open_items)} item(s) to confirm"
                              f"{'' if page.is_published else ' [unpublished]'}")
