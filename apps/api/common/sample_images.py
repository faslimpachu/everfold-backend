"""
Procedurally generated sample imagery (no third-party photos, no licensing concerns).
Used ONLY for development seed data and template previews.
"""
from __future__ import annotations

import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter

PALETTES = [
    {"sky": [(255, 214, 165), (250, 160, 120)], "sun": (255, 244, 214), "hills": [(196, 120, 92), (150, 86, 74), (98, 60, 58)], "water": (240, 170, 140)},
    {"sky": [(170, 210, 235), (232, 240, 236)], "sun": (255, 252, 230), "hills": [(122, 160, 128), (82, 124, 98), (52, 88, 74)], "water": (150, 196, 210)},
    {"sky": [(64, 72, 120), (232, 140, 120)], "sun": (255, 220, 170), "hills": [(80, 70, 110), (58, 50, 86), (36, 32, 60)], "water": (120, 100, 140)},
    {"sky": [(250, 236, 210), (238, 196, 150)], "sun": (255, 255, 240), "hills": [(214, 170, 120), (180, 130, 90), (130, 90, 70)], "water": (230, 200, 160)},
    {"sky": [(196, 226, 220), (250, 246, 232)], "sun": (255, 250, 236), "hills": [(160, 190, 150), (110, 150, 120), (70, 110, 96)], "water": (170, 210, 200)},
    {"sky": [(255, 190, 170), (255, 236, 200)], "sun": (255, 255, 245), "hills": [(222, 140, 130), (176, 100, 110), (120, 70, 90)], "water": (250, 190, 170)},
]


def landscape(width: int, height: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    pal = PALETTES[seed % len(PALETTES)]
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    (r1, g1, b1), (r2, g2, b2) = pal["sky"]
    for y in range(height):
        t = y / max(1, height - 1)
        draw.line([(0, y), (width, y)], fill=(int(r1 + (r2 - r1) * t), int(g1 + (g2 - g1) * t), int(b1 + (b2 - b1) * t)))
    sun_r = int(min(width, height) * rnd.uniform(0.08, 0.14))
    sx, sy = int(width * rnd.uniform(0.25, 0.75)), int(height * rnd.uniform(0.25, 0.42))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([sx - sun_r * 2, sy - sun_r * 2, sx + sun_r * 2, sy + sun_r * 2], fill=(*pal["sun"], 70))
    img.paste(glow.filter(ImageFilter.GaussianBlur(sun_r)), (0, 0), glow.filter(ImageFilter.GaussianBlur(sun_r)))
    draw.ellipse([sx - sun_r, sy - sun_r, sx + sun_r, sy + sun_r], fill=pal["sun"])
    horizon = height * rnd.uniform(0.55, 0.68)
    for layer, color in enumerate(pal["hills"]):
        base = horizon + layer * height * 0.07
        amp = height * (0.12 - layer * 0.025)
        freq = rnd.uniform(1.2, 2.4) + layer
        phase = rnd.uniform(0, math.tau)
        pts = [(0, height)]
        for x in range(0, width + 8, 8):
            y = base - amp * (0.5 + 0.5 * math.sin(phase + freq * math.tau * x / width)) * (0.7 + 0.3 * math.sin(x / width * 9 + layer))
            pts.append((x, y))
        pts.append((width, height))
        draw.polygon(pts, fill=color)
    return img


def jpeg_bytes(img: Image.Image, quality: int = 88) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()
