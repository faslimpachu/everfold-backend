"""Load a catalogue exported with `export_store` into this (new) server.

    python manage.py import_store /import            # folder holding store-data.json and store-media.tar.gz

Refuses to run if the shop already has products, unless --force (records with the same id are then
overwritten). Customer data is never part of the export.
"""
from __future__ import annotations

import tarfile
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Import catalogue and content exported with export_store."

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--force", action="store_true", help="Import even if products already exist")

    def handle(self, *args, **opts):
        from apps.catalog.models import Product

        folder = Path(opts["folder"])
        data = folder / "store-data.json"
        media = folder / "store-media.tar.gz"
        if not data.exists():
            raise CommandError(f"{data} not found")
        if Product.objects.exists() and not opts["force"]:
            raise CommandError("This shop already has products. Use --force to overwrite matching records.")
        call_command("loaddata", str(data), verbosity=1)
        if media.exists():
            if settings.PUBLIC_STORAGE_BACKEND == "s3":
                # unpack to a temporary folder, then upload into the public bucket
                with tempfile.TemporaryDirectory() as tmp:
                    with tarfile.open(media, "r:gz") as tar:
                        tar.extractall(tmp, filter="data")  # blocks absolute paths and ../ escapes
                    call_command("sync_public_media", "--source", tmp)
            else:
                root = Path(settings.MEDIA_ROOT)
                root.mkdir(parents=True, exist_ok=True)
                with tarfile.open(media, "r:gz") as tar:
                    tar.extractall(root, filter="data")  # blocks absolute paths and ../ escapes
                self.stdout.write(f"Media unpacked into {root}")
        try:
            from apps.cms.revalidation import request_storefront_revalidation

            request_storefront_revalidation()
        except Exception:  # noqa: BLE001 - the storefront refreshes on its timer anyway
            pass
        self.stdout.write(self.style.SUCCESS("Store imported."))
