"""Submit Everfold's WhatsApp message templates to Meta for approval.

    python manage.py whatsapp_templates                    # dry run (account from WHATSAPP_BUSINESS_ACCOUNT_ID, or --waba ID): shows what would be sent
    python manage.py whatsapp_templates --submit           # creates them in Meta
    python manage.py whatsapp_templates --status           # shows approval status

Names and variable order match the WhatsApp notification templates in admin
(Content > Notification templates). Templates that already exist are left untouched.
"""
from __future__ import annotations

import json

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.whatsapp_templates import TEMPLATES


class Command(BaseCommand):
    help = "Create Everfold's WhatsApp templates in Meta (dry run unless --submit)."

    def add_arguments(self, parser):
        parser.add_argument("--waba", default="", help="WhatsApp Business Account ID (default: WHATSAPP_BUSINESS_ACCOUNT_ID)")
        parser.add_argument("--submit", action="store_true", help="Actually create the templates in Meta")
        parser.add_argument("--status", action="store_true", help="List the account's templates and their approval status")

    def handle(self, *args, **opts):
        if not settings.WHATSAPP_ACCESS_TOKEN:
            raise CommandError("WHATSAPP_ACCESS_TOKEN is not set in apps/api/.env.")
        waba = opts["waba"] or settings.WHATSAPP_BUSINESS_ACCOUNT_ID
        if not waba:
            raise CommandError("Pass --waba or set WHATSAPP_BUSINESS_ACCOUNT_ID in apps/api/.env.")
        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{waba}/message_templates"
        headers = {"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}

        r = requests.get(url, params={"fields": "name,status,category,language,rejected_reason", "limit": 200}, headers=headers, timeout=20)
        data = r.json() if r.content else {}
        if r.status_code >= 400:
            raise CommandError(f"Meta refused access to that account: {(data.get('error') or {}).get('message', r.status_code)}")
        existing = {(t["name"], t["language"]): t for t in data.get("data", [])}

        if opts["status"]:
            for t in sorted(existing.values(), key=lambda t: t["name"]):
                reason = t.get("rejected_reason")
                self.stdout.write(f"{t['name']:<22} {t['status']:<10} {t['category']:<15} {t['language']}{f'  ({reason})' if reason and reason != 'NONE' else ''}")
            return

        for tpl in TEMPLATES:
            key = (tpl["name"], tpl["language"])
            if key in existing:
                self.stdout.write(f"{tpl['name']:<22} already exists ({existing[key]['status']}), skipped")
                continue
            if not opts["submit"]:
                self.stdout.write(f"{tpl['name']:<22} would be submitted ({tpl['category']})")
                continue
            resp = requests.post(url, json=tpl, headers=headers, timeout=20)
            body = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                err = body.get("error") or {}
                detail = err.get("error_user_msg") or err.get("message") or json.dumps(err)[:200]
                self.stdout.write(self.style.ERROR(f"{tpl['name']:<22} rejected: {detail}"))
            else:
                self.stdout.write(self.style.SUCCESS(f"{tpl['name']:<22} submitted, status {body.get('status', 'PENDING')}"))
        if not opts["submit"]:
            self.stdout.write("Dry run only. Add --submit to create them.")
