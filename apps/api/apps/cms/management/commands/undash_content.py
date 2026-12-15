"""Remove em dashes from store copy kept in the database (pages, FAQs, sections, products, emails, settings).

Never touches calendar designs, customer designs, orders, payments or customer messages.
Dry run by default; pass --apply to write.
"""
from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import models

from common.dashes import undash

APPS = ("cms", "catalog", "cart", "design_templates", "notifications", "shipping", "core", "settings_app", "seo")
SKIP_MODELS = {"contactmessage", "newslettersubscriber", "templateversion", "design", "designversion", "cart", "cartitem", "asset", "templateasset"}
SKIP_FIELDS = {"document", "payload", "slug", "email", "phone", "code", "key", "url", "image", "password"}


def clean(value):
    if isinstance(value, str):
        return undash(value)
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    return value


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, apply=False, **opts):
        total = 0
        for model in apps.get_models():
            if model._meta.app_label not in APPS or model._meta.model_name in SKIP_MODELS:
                continue
            fields = [f for f in model._meta.concrete_fields
                      if isinstance(f, (models.CharField, models.TextField, models.JSONField)) and f.name not in SKIP_FIELDS and not f.choices]
            if not fields:
                continue
            for obj in model.objects.all().only("pk", *[f.name for f in fields]):
                changes = {}
                for f in fields:
                    old = getattr(obj, f.name)
                    new = clean(old)
                    if new != old:
                        changes[f.name] = new
                if changes:
                    total += 1
                    self.stdout.write(f"{model._meta.label} #{obj.pk}: {', '.join(changes)}")
                    if apply:
                        model.objects.filter(pk=obj.pk).update(**changes)  # no signals; one revalidation below
        if apply and total:
            from apps.cms.revalidation import request_storefront_revalidation

            request_storefront_revalidation()
        self.stdout.write(self.style.SUCCESS(f"{'Updated' if apply else 'Would update'} {total} records"))
