"""Load the built-in Creative Assets Library (packages/design-core/src/studio/assets-library.json)."""
import json

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.design_templates.models import CreativeAsset

FIELDS = ["name", "description", "collection", "asset_type", "style", "tags", "colors", "compatibility", "data", "is_featured", "sort_order"]


class Command(BaseCommand):
    help = "Create/update built-in creative assets. Admin-created or admin-edited (non built-in) assets are never touched."

    def handle(self, *args, **opts):
        path = settings.FONT_MANIFEST.parent / "studio" / "assets-library.json"
        library = json.loads(path.read_text(encoding="utf-8"))
        created = updated = skipped = 0
        for item in library["assets"]:
            obj = CreativeAsset.objects.filter(key=item["key"]).first()
            if obj and not obj.is_builtin:
                skipped += 1
                continue
            if obj is None:
                obj = CreativeAsset(key=item["key"], is_builtin=True, status="published")
                created += 1
            else:
                updated += 1
            for f in FIELDS:
                setattr(obj, f, item.get(f, getattr(obj, f)))
            obj.save()
        self.stdout.write(self.style.SUCCESS(f"Creative assets: {created} created, {updated} updated, {skipped} kept (admin-owned)."))
