"""Everfold logo build: outlines the wordmark from Inter Bold and writes public/brand/*.svg, the React component and app/icon.svg.

Run: apps/api/.venv/Scripts/python -I docs/brand/build_wordmark.py .
"""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(sys.argv[1])
OUT = ROOT / "apps" / "web" / "public" / "brand"
OUT.mkdir(parents=True, exist_ok=True)
INK, COBALT, MARIGOLD, WHITE = "#182B3A", "#B49A68", "#B49A68", "#F7F7F3"

font = TTFont(ROOT / "assets" / "fonts" / "Inter-Bold.ttf")
gs, cmap, UPM = font.getGlyphSet(), font.getBestCmap(), 2048

TEXT = "everfold"
TRACK = -0.028 * UPM                      # tighter than text setting: display wordmark
KERN = {"rf": -40, "fo": -10, "ve": 10, "ev": 10, "ol": 0, "ld": 0}  # optical touch-ups

# custom 'l': Inter's stem is x 128..428, cap 1490. Fold = one stem-width square.
L_X0, L_X1, L_TOP = 128, 428, 1490
FOLD = L_X1 - L_X0
GAP = 46


D_X1, D_TOP = 1163, 1490          # d stem top-right corner
FOLD = 235                          # dog-ear size (stem is 300 wide)
GAP = 30


def build(size=100, pad_x=4, pad_top=10):
    """Return (ink_path, fold_path, mask_cut, width, height) in px."""
    scale = size / UPM
    base = pad_top + 1560 * scale
    ink = SVGPathPen(gs)
    fold_d = cut_d = ""
    x = 0.0
    for i, ch in enumerate(TEXT):
        if i:
            x += KERN.get(TEXT[i - 1] + ch, 0)
        ox = pad_x + x * scale
        def P(px, py):
            return f"{ox + px * scale:.2f} {base - py * scale:.2f}"
        gs[cmap[ord(ch)]].draw(TransformPen(ink, (scale, 0, 0, -scale, ox, base)))
        if ch == "d":
            a = D_X1 - FOLD
            # remove the corner square (plus gap) from the ink, then lay the folded flap in it
            cut_d = f"M{P(a - GAP, D_TOP + 20)}L{P(D_X1 + 20, D_TOP + 20)}L{P(D_X1 + 20, D_TOP - FOLD - GAP)}L{P(a - GAP, D_TOP - FOLD - GAP)}Z"
            fold_d = f"M{P(a, D_TOP)}L{P(D_X1, D_TOP - FOLD)}L{P(a, D_TOP - FOLD)}Z"
        x += gs[cmap[ord(ch)]].width + TRACK
    width = pad_x * 2 + (x - TRACK) * scale
    height = base + 30 * scale + pad_top * 0.2
    return ink.getCommands(), fold_d, cut_d, width, height


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.1f} {h:.1f}" '
            f'role="img" aria-label="Everfold">{body}</svg>\n')


ink_d, fold_d, cut_d, W, H = build()
variants = {
    "everfold-wordmark": (INK, COBALT),
    "everfold-wordmark-dark": (WHITE, MARIGOLD),
    "everfold-wordmark-mono": (INK, INK),
    "everfold-wordmark-reverse": (WHITE, WHITE),
}
for name, (ink_c, fold_c) in variants.items():
    mask = (f'<defs><mask id="ef-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="{W:.1f}" height="{H:.1f}">'
            f'<rect width="{W:.1f}" height="{H:.1f}" fill="#fff"/><path d="{cut_d}" fill="#000"/></mask></defs>')
    (OUT / f"{name}.svg").write_text(svg(W, H, mask + f'<path d="{ink_d}" fill="{ink_c}" mask="url(#ef-cut)"/><path d="{fold_d}" fill="{fold_c}"/>'))

# symbol: an "e" monogram on a tile that carries the same dog-ear as the wordmark's d
from fontTools.pens.boundsPen import BoundsPen
eg = gs[cmap[ord("e")]]
bp = BoundsPen(gs); eg.draw(bp); ex0, ey0, ex1, ey1 = bp.bounds


def monogram(tile, letter, fold, s=64, r=15, F=17, g=2.6):
    e_h = 30.0
    sc = e_h / (ey1 - ey0)
    tx = s / 2 - (ex0 + ex1) / 2 * sc
    ty = s / 2 + 1.5 + (ey0 + ey1) / 2 * sc
    pen = SVGPathPen(gs); eg.draw(TransformPen(pen, (sc, 0, 0, -sc, tx, ty)))
    tile_d = (f"M{r} 0H{s - F - g}V{F + g}H{s}V{s - r}A{r} {r} 0 0 1 {s - r} {s}H{r}"
              f"A{r} {r} 0 0 1 0 {s - r}V{r}A{r} {r} 0 0 1 {r} 0Z")
    return (f'<path d="{tile_d}" fill="{tile}"/><path d="M{s - F} 0L{s} {F}H{s - F}Z" fill="{fold}"/>'
            f'<path d="{pen.getCommands()}" fill="{letter}"/>')


(OUT / "everfold-symbol.svg").write_text(svg(64, 64, monogram(INK, WHITE, COBALT)))
(OUT / "everfold-app-icon.svg").write_text(svg(64, 64, monogram(INK, WHITE, MARIGOLD)))
(OUT / "everfold-app-icon-cobalt.svg").write_text(svg(64, 64, monogram(COBALT, WHITE, MARIGOLD)))
print("ok", round(W, 1), round(H, 1))

# ---- React component for the web app (generated; edit build_wordmark.py, not the TSX) ----
TSX = ROOT / "apps" / "web" / "src" / "components" / "brand" / "everfold-logo.tsx"
TSX.parent.mkdir(parents=True, exist_ok=True)
TSX.write_text(f"""'use client';

import {{ useId }} from 'react';

/*
 * Everfold logo. Generated from Inter Bold outlines by docs/brand/build_wordmark.py — do not hand-edit paths.
 * Signature detail: the dog-eared corner on the "d" (a kept page). Ink follows currentColor.
 */
const INK = '{ink_d}';
const CUT = '{cut_d}';
const FOLD = '{fold_d}';

export function EverfoldWordmark({{ inverted = false, className, title = 'Everfold' }}: {{ inverted?: boolean; className?: string; title?: string }}) {{
  const id = useId().replace(/:/g, '');
  return (
    <svg viewBox="0 0 {W:.1f} {H:.1f}" className={{className}} role="img" aria-label={{title}}>
      <defs>
        <mask id={{`ef-cut-${{id}}`}} maskUnits="userSpaceOnUse" x="0" y="0" width="{W:.1f}" height="{H:.1f}">
          <rect width="{W:.1f}" height="{H:.1f}" fill="#fff" />
          <path d={{CUT}} fill="#000" />
        </mask>
      </defs>
      <path d={{INK}} fill="currentColor" mask={{`url(#ef-cut-${{id}})`}} />
      <path d={{FOLD}} fill={{inverted ? '{MARIGOLD}' : '{COBALT}'}} />
    </svg>
  );
}}
""", encoding="utf-8")

# favicon (Next.js app/icon.svg convention)
(ROOT / "apps" / "web" / "src" / "app" / "icon.svg").write_text((OUT / "everfold-app-icon.svg").read_text())
print("tsx + icon written")
