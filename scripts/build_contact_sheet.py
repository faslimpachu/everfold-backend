"""Pilot contact sheet: cover + a representative month for every collection, labelled.
Usage: apps/api/.venv/Scripts/python scripts/build_contact_sheet.py"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "collections" / "pilot"
data = json.loads((ROOT / "apps/api/apps/design_templates/seed/collections/pilot.json").read_text(encoding="utf-8"))
F = ROOT / "assets" / "fonts"
title_f = ImageFont.truetype(str(F / "InstrumentSerif-Regular.ttf"), 46)
name_f = ImageFont.truetype(str(F / "InstrumentSerif-Regular.ttf"), 34)
meta_f = ImageFont.truetype(str(F / "Manrope-Regular.ttf"), 17)
H = 430  # page height in the sheet
REP = {"golden-hours": 1, "little-chapters": 1, "twelve-months-of-us": 1, "film-journal": 5, "meridian": 1, "monolith": 1, "riviera": 5, "herbarium": 5, "twenty-seven": 1, "bauhaus-days": 5}


def page(slug, name):
    im = Image.open(OUT / slug / f"{name}.png").convert("RGB")
    return im.resize((round(im.width * H / im.height), H), Image.Resampling.LANCZOS)


def shadowed(canvas, im, x, y):
    sh = Image.new("RGB", (im.width, im.height), (205, 200, 192))
    canvas.paste(sh, (x + 6, y + 8))
    canvas.paste(im, (x, y))


cells = []
for col in data["collections"]:
    m = REP[col["slug"]]
    cells.append((col, page(col["slug"], "cover"), page(col["slug"], f"month-{m:02d}"), m))
cell_w = max(c.width + mo.width for _, c, mo, _ in cells) + 40
cols, pad, label_h = 2, 70, 92
rows = (len(cells) + cols - 1) // cols
W = cols * cell_w + (cols + 1) * pad
Ht = 170 + rows * (H + label_h + pad) + 40
sheet = Image.new("RGB", (W, Ht), (236, 232, 225))
d = ImageDraw.Draw(sheet)
d.text((pad, 52), "EVERFOLD — Pilot Collection 2027", font=title_f, fill=(40, 34, 30))
d.text((pad, 112), "10 collections · 5 categories · 5 portrait + 5 landscape · rendered by the production PDF renderer with sample photos and sample special dates",
       font=meta_f, fill=(110, 102, 94))
for i, (col, cover, month, m) in enumerate(cells):
    cx = pad + (i % cols) * (cell_w + pad)
    cy = 170 + (i // cols) * (H + label_h + pad)
    d.text((cx, cy), col["name"], font=name_f, fill=(40, 34, 30))
    fmt = "A5 portrait" if col["orientation"] == "portrait" else "A5 landscape"
    d.text((cx, cy + 46), f"{col['categoryName'].upper()}  ·  {fmt}  ·  {col['style']}  ·  {col['editablePhotoCount']} photo slots  ·  cover + month {m:02d}",
           font=meta_f, fill=(120, 112, 104))
    y = cy + label_h
    shadowed(sheet, cover, cx, y)
    shadowed(sheet, month, cx + cover.width + 28, y)
sheet.save(OUT / "contact-sheet.png", optimize=True)
small = sheet.copy(); small.thumbnail((2000, 4000), Image.Resampling.LANCZOS); small.save(OUT / "contact-sheet-small.jpg", quality=88)
print(sheet.size)
