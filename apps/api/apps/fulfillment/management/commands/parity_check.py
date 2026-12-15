"""Compare the editor's on-screen preview with the print PDF, page by page.

    python manage.py parity_check <design-uuid> --editor-dir DIR [--pages 0,1,6]

DIR holds editor captures named page-<index>.png (the preview canvas at trim size, e.g. saved by the
Playwright test e2e/parity.spec.ts). Each page of the real print PDF is rendered, cropped to the trim box,
scaled to the capture's size and compared. Prints one JSON object; exit code 0 (thresholds are the caller's).
"""
from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageChops, ImageStat

from apps.designs.models import Design
from apps.fulfillment.renderer.pdf import RenderOptions, render_document_pdf
from apps.fulfillment.services import _assets_for, holidays_for


def _compare(a: Image.Image, b: Image.Image) -> dict:
    diff = ImageChops.difference(a, b)
    r, g, bl = diff.split()
    worst = ImageChops.lighter(ImageChops.lighter(r, g), bl)
    over = worst.point(lambda v: 255 if v > 48 else 0).histogram()[255]
    mean = sum(ImageStat.Stat(diff).mean) / 3
    cast = [round(x - y, 2) for x, y in zip(ImageStat.Stat(a).mean, ImageStat.Stat(b).mean, strict=True)]
    return {"mean": round(mean, 2), "over48": round(over / (a.width * a.height), 4), "cast": cast}


class Command(BaseCommand):
    help = "Compare editor preview captures with the print PDF."

    def add_arguments(self, parser):
        parser.add_argument("design")
        parser.add_argument("--editor-dir", required=True)
        parser.add_argument("--pages", default="0,1,6")

    def handle(self, *args, **opts):
        import pypdfium2 as pdfium

        try:
            design = Design.objects.get(public_id=opts["design"])
        except (Design.DoesNotExist, ValueError) as exc:
            raise CommandError("Design not found") from exc
        doc = design.document
        folder = Path(opts["editor_dir"])
        pdf = render_document_pdf(doc, _assets_for(doc), RenderOptions(dpi=150, holidays=holidays_for(doc)))
        pdfdoc = pdfium.PdfDocument(pdf)
        page = doc["page"]
        full_w = page["widthMm"] + 2 * page["bleedMm"]
        results = []
        for idx in [int(x) for x in opts["pages"].split(",") if x.strip()]:
            editor = Image.open(folder / f"page-{idx}.png").convert("RGB")
            pts_w, _ = pdfdoc[idx].get_size()
            scale = editor.width / page["widthMm"] * full_w / pts_w  # trim width in the PDF == capture width
            server = pdfdoc[idx].render(scale=scale).to_pil().convert("RGB")
            bleed_px = page["bleedMm"] * editor.width / page["widthMm"]
            box = (round(bleed_px), round(bleed_px), round(bleed_px) + editor.width, round(bleed_px) + editor.height)
            server = server.crop(box)
            if server.size != editor.size:
                server = server.resize(editor.size, Image.Resampling.LANCZOS)
            best = None
            for dx in (-2, -1, 0, 1, 2):
                for dy in (-2, -1, 0, 1, 2):
                    shifted = ImageChops.offset(server, dx, dy)
                    m = _compare(editor.crop((3, 3, editor.width - 3, editor.height - 3)), shifted.crop((3, 3, editor.width - 3, editor.height - 3)))
                    if best is None or m["mean"] < best["mean"]:
                        best = {**m, "shift": [dx, dy]}
            server.save(folder / f"server-{idx}.png")
            results.append({"page": idx, "kind": doc["pages"][idx]["kind"], "size": list(editor.size), **best})
        self.stdout.write(json.dumps({"design": str(design.public_id), "pages": results}))
