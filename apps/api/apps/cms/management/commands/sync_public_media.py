"""Upload public media (catalogue, template and CMS images) into the configured public storage.

    python manage.py sync_public_media                       # from PUBLIC_MEDIA_ROOT
    python manage.py sync_public_media --source /path --dry-run

Used when moving from local disk to an S3-compatible bucket (Cloudflare R2). Keeps every file's name,
so the paths stored in the database keep working. Existing objects are left alone unless --overwrite.
Never touches private storage (customer photos, PDFs).
"""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.files.storage import storages
from django.core.management.base import BaseCommand, CommandError

SKIP_PREFIXES = ("e2e-test/",)


class Command(BaseCommand):
    help = "Upload public media files into the public storage (keeps names)."

    def add_arguments(self, parser):
        parser.add_argument("--source", default="", help="Folder to upload (default PUBLIC_MEDIA_ROOT)")
        parser.add_argument("--overwrite", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        source = Path(opts["source"] or settings.MEDIA_ROOT)
        if not source.is_dir():
            raise CommandError(f"{source} is not a folder")
        storage = storages["default"]
        if opts["source"] == "" and settings.PUBLIC_STORAGE_BACKEND == "local":
            raise CommandError("Public storage is local disk already: set PUBLIC_STORAGE_BACKEND=s3 first.")
        uploaded = skipped = 0
        for path in sorted(p for p in source.rglob("*") if p.is_file()):
            name = path.relative_to(source).as_posix()
            if name.startswith(SKIP_PREFIXES) or path.name.startswith("."):
                continue
            if not opts["overwrite"] and storage.exists(name):
                skipped += 1
                continue
            if not opts["dry_run"]:
                if opts["overwrite"] and storage.exists(name):
                    storage.delete(name)
                with path.open("rb") as fh:
                    saved = storage.save(name, fh)
                if saved != name:  # storage renamed it: the database would point at the wrong file
                    raise CommandError(f"Storage renamed {name} to {saved}; aborting.")
            uploaded += 1
            if uploaded % 200 == 0:
                self.stdout.write(f"  {uploaded} uploaded…")
        verb = "Would upload" if opts["dry_run"] else "Uploaded"
        self.stdout.write(self.style.SUCCESS(f"{verb} {uploaded} files; {skipped} already present."))
