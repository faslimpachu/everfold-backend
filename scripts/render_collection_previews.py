"""Render EVERFOLD collection previews with the PRODUCTION renderer (apps/fulfillment/renderer/pdf.py).

Each collection document is rendered to a print PDF exactly as an order would be (fonts embedded,
photos cropped from originals, holidays from the database), with the sample photos from
assets/sample-photos dropped into its empty frames and the sample special dates added. Pages are then
rasterised for review: PNG previews, thumbnails and a contact sheet.

Usage (needs PyMuPDF for rasterising; the API venv does not ship it):
    PYTHONPATH=<dir with fitz> apps/api/.venv/Scripts/python scripts/render_collection_previews.py [slug ...] [--pages cover,1,5]
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import fitz  # noqa: E402  (PyMuPDF)
from PIL import Image, ImageOps  # noqa: E402

from apps.calendars.services import holidays_for_document  # noqa: E402
from apps.fulfillment.renderer.pdf import PDFRenderer, RenderOptions  # noqa: E402

SEED = ROOT / "apps" / "api" / "apps" / "design_templates" / "seed" / "collections" / "pilot.json"
PHOTOS = ROOT / "assets" / "sample-photos"
OUT = ROOT / "docs" / "collections" / "pilot"


class PreviewRenderer(PDFRenderer):
    """Production renderer, reading sample photos from disk instead of private storage."""

    def _load_original(self, asset_id: str) -> Image.Image:
        if asset_id not in self._image_cache:
            key = asset_id.removeprefix("sample:")
            path = PHOTOS / f"{key}.jpg"
            img = ImageOps.exif_transpose(Image.open(path if path.exists() else PHOTOS / f"{key}.png"))
            img.load()
            self._image_cache[asset_id] = img
        return self._image_cache[asset_id]


def with_samples(col: dict, variant: dict | None = None) -> dict:
    doc = copy.deepcopy(col["document"])
    if variant:  # calendar-data variants regenerate dates inside the unchanged design
        doc["calendar"].update({k: v for k, v in variant.items() if k != "holidays"})
        doc["calendar"]["holidays"] = {**doc["calendar"].get("holidays", {}), **variant.get("holidays", {})}
    samples = col["samplePhotos"]
    for page in doc["pages"]:
        for el in page["elements"]:
            if el["type"] == "image" and el["id"] in samples:
                s = samples[el["id"]]
                el["assetId"] = f"sample:{s['key']}"
                el["placeholder"] = False
    doc["events"] = col["sampleEvents"]
    return doc


def render(col: dict, dpi: int, variant: dict | None = None) -> bytes:
    doc = with_samples(col, variant)
    opts = RenderOptions(dpi=dpi, title=col["name"], holidays=holidays_for_document(doc))
    return PreviewRenderer(doc, {}, opts).render()


def rasterise(pdf: bytes, page_index: int, width_px: int, trim_only: bool, page_spec: dict) -> Image.Image:
    pdoc = fitz.open(stream=pdf, filetype="pdf")
    page = pdoc[page_index]
    rect = page.rect
    if trim_only:
        b = page_spec["bleedMm"] * 72 / 25.4
        rect = fitz.Rect(rect.x0 + b, rect.y0 + b, rect.x1 - b, rect.y1 - b)
    zoom = width_px / rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect, alpha=False)
    return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--pages", default="all", help="comma list: cover,1..12,closing or 'all'")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--width", type=int, default=1400)
    ap.add_argument("--pdf", action="store_true", help="also keep the print PDF")
    ap.add_argument("--variant", choices=["sunday-kerala"], help="render a calendar-data variant into <slug>/variants/")
    args = ap.parse_args()
    variant = {"weekStart": 0, "holidays": {"kerala": True, "highlight": True}} if args.variant == "sunday-kerala" else None

    data = json.loads(SEED.read_text(encoding="utf-8"))
    for col in data["collections"]:
        if args.slugs and col["slug"] not in args.slugs:
            continue
        pdf = render(col, args.dpi, variant)
        dest = OUT / col["slug"] / ("variants" if variant else "")
        dest.mkdir(parents=True, exist_ok=True)
        if args.pdf:
            (dest / f"{col['slug']}-print.pdf").write_bytes(pdf)
        pages = col["document"]["pages"]
        wanted = None if args.pages == "all" else set(args.pages.split(","))
        for i, page in enumerate(pages):
            key = "cover" if page["kind"] == "cover" else ("closing" if page["kind"] == "page" else str(page["month"]))
            if wanted and key not in wanted:
                continue
            img = rasterise(pdf, i, args.width, True, col["document"]["page"])
            name = "cover" if key == "cover" else ("closing" if key == "closing" else f"month-{int(key):02d}")
            if variant:
                name = f"{name}-{args.variant}"
            img.save(dest / f"{name}.png", optimize=True)
            if key == "cover" and not variant:
                thumb = img.copy()
                thumb.thumbnail((480, 480), Image.Resampling.LANCZOS)
                thumb.save(dest / "thumb.png", optimize=True)
        print(f"{col['slug']}: rendered {len(pages)} pages -> {dest}")


if __name__ == "__main__":
    main()
