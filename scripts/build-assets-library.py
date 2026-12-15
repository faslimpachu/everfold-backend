"""
Build packages/design-core/src/studio/assets-library.json — the built-in Creative Assets Library.

Every asset is made of EDITABLE document elements (text, shapes, vector paths, patterns, photo frames,
calendar grids) — never flattened images. Year assets use text bindings (year / yearStart / yearEnd) so
they follow the calendar's configured year. All vector artwork is generated here (original, no third-party
clip-art). Seeded into the CreativeAsset table by `manage.py load_creative_assets` (also run by seed_dev).

Run:  python scripts/build-assets-library.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packages" / "design-core" / "src" / "studio" / "assets-library.json"
RES = json.loads((ROOT / "packages" / "design-core" / "src" / "studio" / "resources.json").read_text(encoding="utf-8"))
PT = 25.4 / 72

INK, COBALT, MARIGOLD, CREAM, IVORY, SAGE, TERRA, ROSE, TEAL, GOLD, BLUSH, NAVY, FOREST, PLUM, SAND = (
    "#0E1525", "#2F5BEA", "#F5B544", "#F7F1E6", "#FBF8F2", "#7A8B6F", "#C0643C", "#B5475B", "#2F6F73", "#B8862E", "#F2D7D0",
    "#1F2A44", "#2E4A3A", "#5B2A4A", "#E8DCC4")
ASSETS: list[dict] = []


def r2(n: float) -> float:
    return round(n, 2)


# ---------------------------------------------------------------- element builders (mm, pt)
def base(kind: str, name: str, x, y, w, h, rot=0, op=1):
    return {"type": kind, "name": f"user:{name}", "x": r2(x), "y": r2(y), "width": r2(w), "height": r2(h), "rotation": rot, "opacity": op, "locked": False}


def T(text, x, y, w, size, color=INK, font="Inter", weight="normal", align="center", ls=0.0, lh=1.0, upper=False, binding=None,
      stroke=None, sw=0.0, hollow=False, bg=None, rot=0, op=1, lines=1, name=None, h=None):
    height = h if h is not None else size * PT * lh * lines + 1
    el = base("text", name or (text if len(text) < 24 else text[:22] + "…"), x, y, w, height, rot, op)
    el.update({"text": text, "binding": binding, "role": "custom", "fontFamily": font, "fontWeight": weight, "fontSize": size, "color": color,
               "align": align, "lineHeight": lh, "letterSpacing": ls, "uppercase": upper})
    if stroke:
        el.update({"strokeColor": stroke, "strokeWidth": sw or 0.3, "hollow": hollow})
    if bg:
        el["backgroundColor"] = bg
    return el


def YEAR(x, y, w, size, **kw):
    return T("2027", x, y, w, size, binding="year", name="Year", **kw)


def R(x, y, w, h, fill=None, stroke=None, sw=0.0, radius=0.0, shape="rect", rot=0, op=1, sides=None, name="Shape"):
    el = base("shape", name, x, y, w, h, rot, op)
    el.update({"shape": shape, "fill": fill, "stroke": stroke, "strokeWidth": sw, "cornerRadius": radius})
    if sides:
        el["sides"] = sides
    return el


def LINE(x, y, w, color=INK, sw=0.3, rot=0, name="Rule"):
    return R(x, y, w, 0.6, fill=None, stroke=color, sw=sw, shape="line", rot=rot, name=name)


def G(path, x, y, w, h, fill=INK, stroke=None, sw=0.0, rot=0, op=1, vb=(100, 100), name="Graphic", key=None):
    el = base("graphic", name, x, y, w, h, rot, op)
    el.update({"path": path, "viewBox": list(vb), "fill": fill, "stroke": stroke, "strokeWidth": sw, "assetKey": key})
    return el


def P(pattern, x, y, w, h, color=INK, bg=None, scale=6.0, density=0.5, angle=0, lw=0.3, motif=None, seed=None, op=1, name=None):
    el = base("pattern", name or f"{pattern.title()} pattern", x, y, w, h, 0, op)
    el.update({"pattern": pattern, "scale": scale, "density": density, "angle": angle, "color": color, "background": bg, "lineWidth": lw})
    if motif:
        el["motif"] = {"path": motif, "viewBox": [100, 100]}
    if seed is not None:
        el["seed"] = seed
    return el


def IMG(x, y, w, h, mask="rect", radius=0.0, name="Photo frame"):
    el = base("image", name, x, y, w, h)
    el.update({"assetId": None, "crop": {"zoom": 1, "panX": 0.5, "panY": 0.5, "rotate": 0}, "placeholder": True, "cornerRadius": radius,
               "borderColor": None, "borderWidth": 0, "mask": mask})
    return el


def GRID(x, y, w, h, font="Inter", size=12, color=INK, weekend=TERRA, header=None, lines=None, align="center", labels=True, marker="circle"):
    el = base("calendarGrid", "Calendar grid", x, y, w, h)
    el.update({"month": 1, "style": {"fontFamily": font, "fontWeight": "normal", "fontSize": size, "headerFontSize": max(6, size * 0.55), "headerStyle": "short",
               "textColor": color, "headerColor": color, "headerBackground": header, "weekendColor": weekend, "holidayColor": weekend, "eventColor": COBALT,
               "gridLineColor": lines, "dayAlign": align, "showEventLabels": labels, "markerShape": marker}})
    return el


def asset(key, name, collection, elements, box, style, tags=(), colors=(), kind="elements", placement="center", featured=False, desc="", compat=()):
    ASSETS.append({"key": key, "name": name, "description": desc, "collection": collection, "asset_type": kind, "style": style, "tags": list(tags),
                   "colors": sorted({c.upper() for c in colors}), "compatibility": list(compat), "is_featured": featured,
                   "data": {"box": [r2(box[0]), r2(box[1])], "placement": placement, "elements": elements}})


# ---------------------------------------------------------------- vector path generators (viewBox 100×100)
def f(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


def poly_path(pts):
    return "M" + " L".join(f"{f(x)} {f(y)}" for x, y in pts) + " Z"


def circle_path(cx, cy, r):
    return f"M{f(cx - r)} {f(cy)} A{f(r)} {f(r)} 0 1 0 {f(cx + r)} {f(cy)} A{f(r)} {f(r)} 0 1 0 {f(cx - r)} {f(cy)} Z"


def ellipse_path(cx, cy, rx, ry):
    return f"M{f(cx - rx)} {f(cy)} A{f(rx)} {f(ry)} 0 1 0 {f(cx + rx)} {f(cy)} A{f(rx)} {f(ry)} 0 1 0 {f(cx - rx)} {f(cy)} Z"


def star_path(points=5, inner=0.45, cx=50, cy=50, r=48, rot=-90):
    pts = []
    for i in range(points * 2):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180 / points)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return poly_path(pts)


def regular_path(sides, cx=50, cy=50, r=48, rot=-90):
    return poly_path([(cx + r * math.cos(math.radians(rot + i * 360 / sides)), cy + r * math.sin(math.radians(rot + i * 360 / sides))) for i in range(sides)])


def smooth_closed(pts):
    """Catmull-Rom → cubic Bézier closed curve."""
    n = len(pts)
    d = f"M{f(pts[0][0])} {f(pts[0][1])}"
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C{f(c1[0])} {f(c1[1])} {f(c2[0])} {f(c2[1])} {f(p2[0])} {f(p2[1])}"
    return d + " Z"


def blob_path(seed, n=8, var=0.28):
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        r = 44 * (1 - var + rnd.random() * var * 1.6)
        pts.append((50 + r * math.cos(a), 50 + r * math.sin(a)))
    return smooth_closed(pts)


def petal(cx, cy, angle, r0, length, width):
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    px, py = -uy, ux
    bx, by = cx + ux * r0, cy + uy * r0
    tx, ty = cx + ux * (r0 + length), cy + uy * (r0 + length)
    m1 = (bx + ux * length * 0.45 + px * width, by + uy * length * 0.45 + py * width)
    m2 = (bx + ux * length * 0.45 - px * width, by + uy * length * 0.45 - py * width)
    return (f"M{f(bx)} {f(by)} Q{f(m1[0])} {f(m1[1])} {f(tx)} {f(ty)} Q{f(m2[0])} {f(m2[1])} {f(bx)} {f(by)} Z")


def flower_path(petals=6, r0=12, length=34, width=12, center=9, rot=-90):
    d = "".join(petal(50, 50, rot + i * 360 / petals, r0, length, width) for i in range(petals))
    return d + circle_path(50, 50, center)


def mandala_path(rings=((8, 10, 14, 6), (12, 26, 18, 7)), center=6):
    d = circle_path(50, 50, center)
    for k, (petals, r0, length, width) in enumerate(rings):
        d += "".join(petal(50, 50, -90 + (i + 0.5 * k) * 360 / petals, r0, length, width) for i in range(petals))
    return d


def leaf_path(vein=True):
    d = "M50 96 C18 74 16 34 50 4 C84 34 82 74 50 96 Z"
    return d + ("M49 88 L51 88 L51 14 L49 14 Z" if vein else "")


def rings_path(n=4, r=46, step=None):
    step = step or r / (n * 2)
    return "".join(circle_path(50, 50, r - i * step) for i in range(n * 2))


def arc_band(r=44, t=12, a0=180, a1=360):
    def pt(rr, a):
        return 50 + rr * math.cos(math.radians(a)), 50 + rr * math.sin(math.radians(a))
    p1, p2, p3, p4 = pt(r, a0), pt(r, a1), pt(r - t, a1), pt(r - t, a0)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return (f"M{f(p1[0])} {f(p1[1])} A{f(r)} {f(r)} 0 {large} 1 {f(p2[0])} {f(p2[1])} L{f(p3[0])} {f(p3[1])} "
            f"A{f(r - t)} {f(r - t)} 0 {large} 0 {f(p4[0])} {f(p4[1])} Z")


HEART = "M50 90 C20 70 4 52 4 32 C4 16 16 6 30 6 C40 6 46 12 50 20 C54 12 60 6 70 6 C84 6 96 16 96 32 C96 52 80 70 50 90 Z"
MOON = "M62 6 A44 44 0 1 0 94 70 A36 36 0 1 1 62 6 Z"
MOUNTAINS = poly_path([(0, 92), (26, 40), (40, 62), (62, 22), (100, 92)])
WAVES = "M0 40 C12 30 24 30 36 40 C48 50 60 50 72 40 C84 30 96 30 100 34 L100 52 C96 48 84 48 72 58 C60 68 48 68 36 58 C24 48 12 48 0 58 Z"
CLOUD = "M24 76 A16 16 0 0 1 22 44 A22 22 0 0 1 60 30 A18 18 0 0 1 86 50 A14 14 0 0 1 82 76 Z"
SUN = circle_path(50, 50, 20) + "".join(poly_path([(50 + 26 * math.cos(math.radians(a - 6)), 50 + 26 * math.sin(math.radians(a - 6))),
                                                  (50 + 44 * math.cos(math.radians(a)), 50 + 44 * math.sin(math.radians(a))),
                                                  (50 + 26 * math.cos(math.radians(a + 6)), 50 + 26 * math.sin(math.radians(a + 6)))]) for a in range(0, 360, 30))
HOUSE = poly_path([(10, 46), (50, 10), (90, 46), (80, 46), (80, 92), (60, 92), (60, 64), (40, 64), (40, 92), (20, 92), (20, 46)])
# Single closed bands, not outer-minus-inner subpaths: subpaths sharing an edge leave a zero-width sliver that
# PDF paints as a hairline the editor never shows (test: packages/design-core/test/collections-print.test.ts).
ARCH = "M18 96 L18 46 A32 32 0 0 1 82 46 L82 96 L72 96 L72 48 A22 22 0 0 0 28 48 L28 96 Z"
TEMPLE = poly_path([(8, 96), (8, 84), (18, 84), (18, 66), (28, 66), (28, 46), (38, 46), (38, 26), (46, 26), (50, 6), (54, 26), (62, 26), (62, 46),
                    (72, 46), (72, 66), (82, 66), (82, 84), (92, 84), (92, 96)])
DIYA = "M8 54 C18 84 82 84 92 54 Z M50 50 C40 40 44 26 50 10 C56 26 60 40 50 50 Z"
LAMP = ("M44 96 L56 96 L54 60 L46 60 Z M30 60 L70 60 L66 54 L34 54 Z M47 54 L53 54 L52 36 L48 36 Z M34 36 L66 36 L60 30 L40 30 Z"
        "M50 26 C45 20 47 12 50 4 C53 12 55 20 50 26 Z")
PAISLEY = "M60 90 C26 92 10 64 22 40 C32 20 58 12 74 22 C88 32 86 52 72 56 C62 59 54 50 60 42 C64 36 72 40 70 46 C80 40 76 26 62 26 C40 26 28 50 38 66 C46 80 66 82 80 74 C74 86 68 90 60 90 Z"
BOAT = "M4 62 C24 76 76 76 96 62 C92 82 8 82 4 62 Z M22 60 C30 38 70 38 78 60 L70 60 C64 46 36 46 30 60 Z"
PALM = ("M48 96 C50 76 52 60 50 44 L54 44 C56 60 56 78 54 96 Z M52 44 C36 30 20 30 6 40 C22 30 38 32 52 44 Z M52 44 C64 26 80 22 96 28 C80 26 64 32 52 44 Z M52 42 C46 24 34 12 22 8 C36 14 46 26 52 42 Z M52 42 C60 24 70 14 84 10 C72 18 62 28 52 42 Z M52 44 C42 46 30 56 24 70 C34 56 44 50 52 44 Z")  # leaves close on their own start point: no shared closing edges (print hairlines)
PLANE = poly_path([(6, 52), (40, 46), (64, 12), (72, 12), (58, 46), (88, 44), (96, 50), (88, 56), (58, 54), (72, 88), (64, 88), (40, 54)])
PIN = "M50 96 C34 72 18 56 18 36 A32 32 0 0 1 82 36 C82 56 66 72 50 96 Z" + circle_path(50, 36, 12)
COMPASS = star_path(4, 0.22) + circle_path(50, 50, 6)
BALLOON = ellipse_path(50, 38, 28, 34) + "M47 72 L53 72 L50 78 Z M49.4 78 L50.6 78 L52 98 L48 98 Z"
GIFT = "M14 40 L46 40 L46 54 L14 54 Z M54 40 L86 40 L86 54 L54 54 Z M20 56 L46 56 L46 94 L20 94 Z M54 56 L80 56 L80 94 L54 94 Z M46 54 L54 54 L54 56 L46 56 Z M50 38 C38 18 18 26 30 36 Z M50 38 C62 18 82 26 70 36 Z"
CAKE = "M14 62 L86 62 L86 94 L14 94 Z M22 44 L78 44 L78 60 L22 60 Z M30 26 L34 26 L34 42 L30 42 Z M48 26 L52 26 L52 42 L48 42 Z M66 26 L70 26 L70 42 L66 42 Z"
PEOPLE = (circle_path(28, 30, 10) + "M12 92 C12 62 44 62 44 92 Z" + circle_path(72, 30, 10) + "M56 92 C56 62 88 62 88 92 Z" + circle_path(50, 52, 8)
          + "M38 96 C38 72 62 72 62 96 Z")
LOTUS = "".join(petal(50, 80, a, 4, 56, 12) for a in (-90, -125, -55, -158, -22)) + "M14 86 C30 96 70 96 86 86 Z"
BUNTING = "M0 10 C30 24 70 24 100 10 L100 13 C70 27 30 27 0 13 Z" + "".join(poly_path([(x, 14 + 0.004 * (x - 50) ** 2 * -1 + 10), (x + 14, 14 + 10 - 0.004 * (x + 14 - 50) ** 2), (x + 7, 52)]) for x in (6, 30, 54, 78))
FERN = "M49 98 L51 98 L51 4 L49 4 Z" + "".join(petal(50, y, a, 0, 34 - (90 - y) * 0.25, 5) for y in range(20, 92, 9) for a in (-150, -30))
SPRIG = "M49 98 L51 98 L51 30 L49 30 Z" + "".join(petal(50, y, a, 0, 22, 8) for y, a in ((36, -130), (50, -50), (62, -130), (76, -50))) + leaf_path(False).replace("M50 96", "M50 34").replace(" 4 ", " 4 ") * 0
TORAN = "M0 8 L100 8 L100 11 L0 11 Z" + "".join(f"M{x} 11 C{x - 7} 26 {x - 4} 42 {x} 50 C{x + 4} 42 {x + 7} 26 {x} 11 Z" for x in range(8, 100, 14))
KOLAM = "".join(circle_path(25 + 25 * (i % 3), 25 + 25 * (i // 3), 3.2) for i in range(9)) + rings_path(2, 44, 4)
CONFETTI = "".join([poly_path([(10, 20), (18, 14), (22, 24)]), circle_path(40, 18, 4), poly_path([(70, 10), (82, 16), (76, 26), (64, 20)]),
                    circle_path(88, 44, 3), poly_path([(16, 60), (24, 70), (12, 74)]), circle_path(52, 56, 3.5), poly_path([(72, 70), (86, 76), (78, 88)]),
                    circle_path(30, 90, 3), poly_path([(50, 82), (58, 92), (46, 96)])])
SPARKLE = "M50 4 C54 38 62 46 96 50 C62 54 54 62 50 96 C46 62 38 54 4 50 C38 46 46 38 50 4 Z"
MONSTERA = (smooth_closed([(50, 6), (84, 20), (96, 50), (80, 84), (50, 96), (20, 84), (4, 50), (16, 20)])
            + "".join(f"M50 {y} L{x} {y - 6} L{x} {y + 2} Z" for x, y in ((86, 30), (92, 52), (84, 74), (14, 30), (8, 52), (16, 74))) + "M49 96 L51 96 L51 18 L49 18 Z")
CUP = "M18 30 L74 30 L68 86 L24 86 Z M74 40 C92 40 92 66 70 66 L71 60 C84 60 84 46 73 46 Z"
FLOURISH = "M4 50 C20 30 36 30 50 50 C64 70 80 70 96 50"
DIVIDER = "M0 50 L40 50 M60 50 L100 50 M50 40 L60 50 L50 60 L40 50 Z"
SWASH = "M6 70 C30 20 60 90 94 30"

VECTORS = [
    # key, name, path, style, tags, fill/stroke
    ("leaf", "Leaf", leaf_path(), "botanical", ["leaf", "nature"], "fill"),
    ("fern", "Fern", FERN, "botanical", ["fern", "leaf"], "fill"),
    ("monstera", "Monstera leaf", MONSTERA, "botanical", ["tropical", "leaf"], "fill"),
    ("sprig", "Sprig", SPRIG, "botanical", ["branch"], "fill"),
    ("daisy", "Daisy", flower_path(12, 10, 32, 6, 8), "floral", ["flower"], "fill"),
    ("bloom", "Six-petal bloom", flower_path(6, 12, 34, 12, 9), "floral", ["flower"], "fill"),
    ("blossom", "Blossom", flower_path(5, 8, 36, 16, 8), "floral", ["flower", "spring"], "fill"),
    ("lotus", "Lotus", LOTUS, "indian", ["lotus", "heritage"], "fill"),
    ("mandala", "Mandala", mandala_path(), "indian", ["rangoli", "heritage"], "fill"),
    ("mandala-fine", "Fine mandala", mandala_path(((12, 8, 12, 4), (16, 22, 16, 4), (24, 40, 8, 3)), 5), "indian", ["rangoli"], "fill"),
    ("kolam", "Kolam dots", KOLAM, "kerala", ["kolam", "heritage"], "fill"),
    ("paisley", "Paisley", PAISLEY, "indian", ["paisley", "heritage"], "fill"),
    ("diya", "Diya lamp", DIYA, "festive", ["diwali", "lamp"], "fill"),
    ("nilavilakku", "Nilavilakku lamp", LAMP, "kerala", ["lamp", "onam", "vishu"], "fill"),
    ("toran", "Mango-leaf toran", TORAN, "kerala", ["toran", "festival"], "fill"),
    ("houseboat", "Houseboat", BOAT, "kerala", ["backwaters", "travel"], "fill"),
    ("palm", "Coconut palm", PALM, "kerala", ["palm", "tropical"], "fill"),
    ("temple", "Temple tower", TEMPLE, "architecture", ["temple", "heritage"], "fill"),
    ("arch-window", "Arch window", ARCH, "architecture", ["arch"], "fill"),
    ("house", "House", HOUSE, "family", ["home"], "fill"),
    ("people", "Family", PEOPLE, "family", ["family", "people"], "fill"),
    ("heart", "Heart", HEART, "celebration", ["love", "anniversary"], "fill"),
    ("balloon", "Balloon", BALLOON, "celebration", ["birthday"], "fill"),
    ("gift", "Gift", GIFT, "celebration", ["gift", "birthday"], "fill"),
    ("cake", "Birthday cake", CAKE, "celebration", ["birthday"], "fill"),
    ("bunting", "Bunting", BUNTING, "celebration", ["party"], "fill"),
    ("confetti", "Confetti", CONFETTI, "celebration", ["party"], "fill"),
    ("sparkle", "Sparkle", SPARKLE, "decorative", ["star", "shine"], "fill"),
    ("sun", "Sun", SUN, "nature", ["summer"], "fill"),
    ("moon", "Crescent moon", MOON, "nature", ["night"], "fill"),
    ("mountains", "Mountains", MOUNTAINS, "nature", ["travel", "landscape"], "fill"),
    ("waves", "Waves", WAVES, "nature", ["sea"], "fill"),
    ("cloud", "Cloud", CLOUD, "nature", ["sky"], "fill"),
    ("plane", "Aeroplane", PLANE, "travel", ["travel"], "fill"),
    ("pin", "Map pin", PIN, "travel", ["travel", "location"], "fill"),
    ("compass", "Compass star", COMPASS, "travel", ["travel"], "fill"),
    ("cup", "Coffee cup", CUP, "lifestyle", ["coffee"], "fill"),
    ("flourish", "Flourish line", FLOURISH, "line-art", ["divider"], "stroke"),
    ("divider", "Diamond divider", DIVIDER, "line-art", ["divider"], "stroke"),
    ("swash", "Swash", SWASH, "line-art", ["line"], "stroke"),
    ("leaf-outline", "Leaf outline", leaf_path(False), "line-art", ["leaf"], "stroke"),
    ("mountain-outline", "Mountain line", MOUNTAINS, "line-art", ["landscape"], "stroke"),
    ("house-outline", "House line", HOUSE, "line-art", ["home"], "stroke"),
    ("heart-outline", "Heart line", HEART, "line-art", ["love"], "stroke"),
]


def build_vectors():
    palette = [FOREST, TERRA, NAVY, GOLD, ROSE, TEAL, INK]
    for i, (key, name, path, style, tags, mode) in enumerate(VECTORS):
        color = palette[i % len(palette)]
        el = G(path, 0, 0, 40, 40, fill=color if mode == "fill" else None, stroke=color if mode == "stroke" else None, sw=0.8 if mode == "stroke" else 0,
               name=name, key=key)
        asset(f"vec-{key}", name, "vectors", [el], (40, 40), style, tags + [style], [color], featured=key in ("monstera", "nilavilakku", "mandala", "houseboat"),
              desc=f"Editable vector — recolour, resize, rotate or flip without quality loss.")
    # existing studio graphics become vectors too (one library)
    for g in RES.get("graphics", []):
        asset(f"vec-studio-{g['key']}", g["name"], "vectors", [G(g["path"], 0, 0, 36, 36, fill=INK, vb=tuple(g["viewBox"]), name=g["name"], key=g["key"])],
              (36, 36), g.get("category", "decorative").lower().replace(" ", "-"), ["studio", g.get("category", "")], [INK])


# ---------------------------------------------------------------- year number styles
def build_number_styles():
    S = "number-styles"
    W = 120
    styles = [
        ("luxury-editorial", "Luxury editorial", [YEAR(0, 0, W, 96, font="Cormorant Garamond", ls=2, color=INK), LINE(40, 38, 40, GOLD, 0.4), T("THE YEAR AHEAD", 0, 42, W, 9, font="Cinzel", ls=6, color=GOLD)], (W, 48), "luxury", [INK, GOLD]),
        ("modern-minimal", "Modern minimalist", [YEAR(0, 0, W, 80, font="Inter", ls=-2, color=INK)], (W, 30), "minimal", [INK]),
        ("bold-geometric", "Bold geometric", [R(0, 0, 54, 54, fill=MARIGOLD, shape="ellipse"), YEAR(4, 10, 112, 92, font="Bebas Neue", color=INK)], (W, 54), "geometric", [INK, MARIGOLD]),
        ("brutalist", "Brutalist block", [R(0, 0, W, 44, fill=INK), YEAR(0, 2, W, 118, font="Bebas Neue", color="#FFFFFF", ls=-2)], (W, 44), "brutalist", [INK, "#FFFFFF"]),
        ("outline", "Outline", [YEAR(0, 0, W, 100, font="Montserrat", weight="bold", color=INK, stroke=INK, sw=0.45, hollow=True)], (W, 38), "minimal", [INK]),
        ("extra-bold", "Extra bold", [YEAR(0, 0, W, 110, font="Poppins", weight="bold", ls=-4, color=COBALT)], (W, 42), "modern", [COBALT]),
        ("thin-line", "Thin line", [YEAR(0, 0, W, 90, font="Josefin Sans", ls=8, color=INK), LINE(0, 36, W, INK, 0.2)], (W, 38), "minimal", [INK]),
        ("serif-editorial", "Serif editorial", [YEAR(0, 0, W, 104, font="Playfair Display", weight="bold", color=INK), T("Volume twenty-seven", 0, 40, W, 11, font="Playfair Display", color=TERRA)], (W, 48), "editorial", [INK, TERRA]),
        ("retro-vintage", "Retro vintage", [R(10, 0, 100, 46, fill=CREAM, stroke=TERRA, sw=0.8, radius=23), YEAR(10, 6, 100, 84, font="Abril Fatface", color=TERRA), T("EST. MEMORIES", 10, 34, 100, 8, font="Josefin Sans", weight="bold", ls=4, color=TERRA)], (W, 46), "vintage", [TERRA, CREAM]),
        ("magazine-cover", "Magazine cover", [T("ISSUE", 0, 0, 40, 10, font="Inter", weight="bold", ls=4, align="left"), YEAR(0, 4, W, 140, font="DM Serif Display", ls=-4, align="left"), LINE(0, 54, W, INK, 0.5), T("THE FAMILY EDITION", 0, 56, W, 9, font="Inter", weight="bold", ls=5, align="left")], (W, 62), "editorial", [INK]),
        ("decorative-script", "Decorative script", [YEAR(0, 0, W, 96, font="Great Vibes", color=ROSE), G(FLOURISH, 30, 32, 60, 10, fill=None, stroke=ROSE, sw=0.4, vb=(100, 100))], (W, 44), "decorative", [ROSE]),
        ("layered", "Layered", [YEAR(3, 3, W, 104, font="Bebas Neue", color=MARIGOLD), YEAR(0, 0, W, 104, font="Bebas Neue", color=INK, stroke=INK, sw=0.4, hollow=True)], (W + 3, 42), "modern", [INK, MARIGOLD]),
        ("cut-out", "Cut-out", [YEAR(0, 0, W, 104, font="Bebas Neue", color=INK, bg=MARIGOLD)], (W, 40), "brutalist", [INK, MARIGOLD]),
        ("overlap", "Overlapping split", [T("20", 0, 0, 70, 150, font="Bebas Neue", binding="yearStart", color=COBALT, op=0.85, name="Year start"), T("27", 42, 18, 70, 150, font="Bebas Neue", binding="yearEnd", color=MARIGOLD, op=0.85, name="Year end")], (112, 72), "geometric", [COBALT, MARIGOLD]),
        ("stacked", "Stacked split", [T("20", 0, 0, 60, 120, font="Playfair Display", weight="bold", binding="yearStart", name="Year start"), T("27", 0, 40, 60, 120, font="Playfair Display", weight="bold", binding="yearEnd", color=TERRA, name="Year end")], (60, 84), "editorial", [INK, TERRA]),
        ("abstract-geo", "Abstract geometric", [R(0, 10, 30, 30, fill=COBALT), R(84, 0, 36, 36, fill=MARIGOLD, shape="ellipse"), R(40, 26, 24, 24, fill=ROSE, shape="triangle"), YEAR(0, 6, W, 92, font="Montserrat", weight="bold", color=INK)], (W, 50), "geometric", [INK, COBALT, MARIGOLD, ROSE]),
        ("experimental", "Artistic experimental", [YEAR(0, 0, W, 112, font="DM Serif Display", color=PLUM, rot=-4), R(6, 26, 108, 4, fill=MARIGOLD, rot=-4)], (W, 44), "artistic", [PLUM, MARIGOLD]),
        ("botanical", "Botanical", [G(SPRIG, 0, 0, 22, 40, fill=FOREST), YEAR(18, 6, 84, 80, font="Cormorant Garamond", weight="bold", color=FOREST), G(SPRIG, 100, 0, 22, 40, fill=FOREST, rot=0)], (124, 42), "botanical", [FOREST]),
        ("poster", "Contemporary poster", [R(0, 0, W, 70, fill=COBALT), YEAR(6, 8, 108, 96, font="Poppins", weight="bold", color="#FFFFFF", align="left"), T("Twelve months. Countless memories.", 6, 52, 100, 10, font="Inter", color="#FFFFFF", align="left")], (W, 70), "modern", [COBALT, "#FFFFFF"]),
        ("monogram", "Minimal monogram", [R(30, 0, 60, 60, fill=None, stroke=INK, sw=0.5, shape="ellipse"), T("20", 30, 12, 60, 44, font="Cormorant Garamond", binding="yearStart", name="Year start"), T("27", 30, 30, 60, 44, font="Cormorant Garamond", weight="bold", binding="yearEnd", name="Year end")], (W, 60), "luxury", [INK]),
        ("photo-frame-year", "Photographic year", [IMG(0, 0, W, 48, radius=4), YEAR(0, 6, W, 96, font="Bebas Neue", color="#FFFFFF", stroke="#FFFFFF", sw=0.5, hollow=True)], (W, 48), "photo", ["#FFFFFF"]),
        ("kasavu", "Kasavu gold", [R(0, 0, W, 3, fill=GOLD), YEAR(0, 6, W, 92, font="Cinzel", weight="bold", color=GOLD), R(0, 41, W, 3, fill=GOLD), R(0, 45, W, 1, fill=GOLD)], (W, 46), "kerala", [GOLD]),
    ]
    for i, (key, name, els, box, style, colors) in enumerate(styles):
        asset(f"year-{key}", f"{name} year", S, els, box, style, ["year", "2027", style], colors, featured=i < 6,
              desc="Follows the calendar year automatically. Every part stays editable — ungroup to restyle digits.")


# ---------------------------------------------------------------- text combinations
def build_text_combos():
    S = "text-combos"
    W = 110
    combos = [
        ("editorial-headline", "Editorial headline", "editorial", [T("ISSUE NO. 27", 0, 0, W, 8, font="Inter", weight="bold", ls=5), T("The quiet hours", 0, 6, W, 44, font="Playfair Display"), T("Moments worth keeping, all year round.", 0, 24, W, 11, font="Inter", color="#5E6A7A")], (W, 30)),
        ("luxury-title", "Luxury title", "luxury", [T("THE", 0, 0, W, 10, font="Cinzel", ls=8, color=GOLD), T("Family Archive", 0, 6, W, 40, font="Cormorant Garamond", weight="bold"), LINE(35, 23, 40, GOLD, 0.4), T("MMXXVII", 0, 25, W, 9, font="Cinzel", ls=6, color=GOLD)], (W, 30)),
        ("minimal-heading", "Minimal heading", "minimal", [T("Our year", 0, 0, W, 36, font="Inter", ls=-1), T("in pictures", 0, 13, W, 14, font="Inter", color="#5E6A7A")], (W, 20)),
        ("geometric-type", "Modern geometric", "geometric", [R(0, 0, 14, 14, fill=COBALT, shape="ellipse"), T("MAKE IT", 18, 0, 92, 14, font="Montserrat", weight="bold", align="left"), T("COUNT", 18, 6, 92, 30, font="Montserrat", weight="bold", align="left", color=COBALT)], (W, 18)),
        ("vintage-badge", "Vintage badge", "vintage", [R(15, 0, 80, 32, fill=None, stroke=TERRA, sw=0.6, radius=16), T("SINCE", 15, 3, 80, 8, font="Josefin Sans", weight="bold", ls=4, color=TERRA), T("The Menons", 15, 8, 80, 30, font="Abril Fatface", color=TERRA), T("HOME · HEART · HISTORY", 15, 22, 80, 7, font="Josefin Sans", ls=3, color=TERRA)], (W, 32)),
        ("magazine-heading", "Magazine heading", "editorial", [T("COVER STORY", 0, 0, W, 8, font="Inter", weight="bold", ls=5, align="left", color=COBALT), T("A year of firsts", 0, 5, W, 46, font="DM Serif Display", align="left"), LINE(0, 23, 30, INK, 0.6), T("12 months, 365 small adventures", 0, 25, W, 10, font="Inter", align="left")], (W, 30)),
        ("artistic-script", "Artistic script", "artistic", [T("with love", 0, 0, W, 48, font="Great Vibes", color=ROSE), T("FROM ALL OF US", 0, 16, W, 9, font="Josefin Sans", ls=6, color=INK)], (W, 22)),
        ("family-caption", "Family caption", "family", [T("Together is our", 0, 0, W, 16, font="Lora"), T("favourite place", 0, 6, W, 34, font="Dancing Script", color=TERRA)], (W, 20)),
        ("memory-caption", "Memory caption", "family", [T("Remember this", 0, 0, W, 28, font="Caveat", color=INK), T("Summer holidays, Munnar", 0, 10, W, 11, font="Inter", color="#5E6A7A")], (W, 15)),
        ("birthday-1", "Birthday wishes", "celebration", [T("Happy", 0, 0, W, 30, font="Dancing Script", color=ROSE), T("BIRTHDAY", 0, 9, W, 36, font="Bebas Neue", ls=6), T("Ammu turns seven!", 0, 22, W, 11, font="Inter", color="#5E6A7A")], (W, 27)),
        ("birthday-2", "Birthday bold", "celebration", [R(0, 0, W, 26, fill=MARIGOLD, radius=13), T("IT'S YOUR DAY", 0, 4, W, 26, font="Bebas Neue", ls=3), T("14 · 03", 0, 14, W, 18, font="Inter", weight="bold")], (W, 26)),
        ("anniversary", "Anniversary", "celebration", [T("Happy Anniversary", 0, 0, W, 34, font="Great Vibes", color=ROSE), T("25 YEARS OF US", 0, 13, W, 10, font="Cinzel", ls=5), G(HEART, 50, 19, 10, 9, fill=ROSE)], (W, 28)),
        ("quote-1", "Inspirational quote", "editorial", [T("“", 0, 0, W, 60, font="Playfair Display", color=MARIGOLD, h=14), T("Collect moments, not things.", 0, 8, W, 22, font="Playfair Display", lines=2, lh=1.15), T("— Anonymous", 0, 26, W, 10, font="Inter", color="#5E6A7A")], (W, 31)),
        ("quote-2", "Minimal quote", "minimal", [LINE(0, 0, 12, INK, 0.4), T("Every day is a fresh start.", 0, 3, W, 18, font="Inter", align="left", lines=2, lh=1.2)], (W, 18)),
        ("month-title", "Month title", "editorial", [T("January", 0, 0, W, 48, font="Playfair Display", binding="monthName", name="Month"), T("2027", 0, 17, W, 11, font="Inter", ls=8, binding="year", color="#5E6A7A", name="Year")], (W, 23)),
        ("month-title-bold", "Bold month", "modern", [T("JANUARY", 0, 0, W, 56, font="Bebas Neue", binding="monthName", upper=True, ls=2, name="Month"), R(0, 19, 20, 1.6, fill=COBALT), T("2027", 24, 18, 40, 10, font="Inter", weight="bold", binding="year", align="left", name="Year")], (W, 23)),
        ("month-title-script", "Script month", "decorative", [T("January", 0, 0, W, 46, font="Great Vibes", binding="monthName", color=ROSE, name="Month"), T("TWENTY TWENTY-SEVEN", 0, 16, W, 8, font="Cinzel", ls=4, name="Year words")], (W, 21)),
        ("seasonal-monsoon", "Monsoon heading", "seasonal", [G(CLOUD, 45, 0, 20, 14, fill=TEAL), T("Monsoon days", 0, 13, W, 30, font="Lora", color=TEAL), T("Rain, chai and long conversations", 0, 24, W, 10, font="Inter", color="#5E6A7A")], (W, 29)),
        ("seasonal-summer", "Summer heading", "seasonal", [G(SUN, 48, 0, 14, 14, fill=MARIGOLD), T("Hello summer", 0, 14, W, 32, font="Poppins", weight="bold", color=TERRA)], (W, 26)),
        ("festival-onam", "Onam", "kerala", [G(flower_path(8, 8, 30, 8, 7), 48, 0, 14, 14, fill=MARIGOLD), T("Happy Onam", 0, 14, W, 34, font="Cinzel", weight="bold", color=GOLD), T("ഓണാശംസകൾ", 0, 27, W, 14, font="Noto Sans Malayalam", color=FOREST)], (W, 34)),
        ("festival-vishu", "Vishu", "kerala", [T("Vishu Kani", 0, 0, W, 34, font="Cormorant Garamond", weight="bold", color=GOLD), T("A golden start to the new year", 0, 12, W, 10, font="Inter", color=FOREST)], (W, 17)),
        ("festival-diwali", "Diwali", "festive", [G(DIYA, 49, 0, 12, 12, fill=MARIGOLD), T("Shubh Deepavali", 0, 12, W, 30, font="Playfair Display", color=PLUM)], (W, 23)),
        ("festival-christmas", "Christmas", "festive", [G(star_path(5, 0.45), 50, 0, 10, 10, fill=GOLD), T("Merry Christmas", 0, 10, W, 32, font="Great Vibes", color=FOREST)], (W, 22)),
        ("decorative-divider", "Decorative layout", "decorative", [G(DIVIDER, 0, 0, W, 6, fill=None, stroke=GOLD, sw=0.4), T("Our story", 0, 6, W, 36, font="Cormorant Garamond", weight="bold"), G(DIVIDER, 0, 20, W, 6, fill=None, stroke=GOLD, sw=0.4)], (W, 26)),
        ("year-date", "Year & date", "modern", [T("01.01", 0, 0, W, 40, font="Bebas Neue", ls=2), T("2027", 0, 13, W, 16, font="Inter", weight="bold", binding="year", color=COBALT, name="Year")], (W, 21)),
        ("big-small", "Big & small", "modern", [T("hello", 0, 0, W, 64, font="Poppins", weight="bold", ls=-3), T("twenty twenty-seven", 0, 21, W, 11, font="Inter", color="#5E6A7A")], (W, 26)),
        ("label-chips", "Label chips", "modern", [T("  FAMILY  ", 0, 0, 34, 9, font="Inter", weight="bold", ls=2, color="#FFFFFF", bg=INK), T("  2027  ", 36, 0, 26, 9, font="Inter", weight="bold", ls=2, color=INK, bg=MARIGOLD, binding=None)], (64, 5)),
        ("handwritten-note", "Handwritten note", "family", [T("Don't forget", 0, 0, W, 24, font="Caveat", color=COBALT), T("to call grandma every Sunday", 0, 8, W, 18, font="Caveat", color=INK)], (W, 15)),
        ("malayalam-title", "Malayalam title", "kerala", [T("നമ്മുടെ കുടുംബം", 0, 0, W, 24, font="Noto Serif Malayalam", weight="bold", color=FOREST), T("Our family", 0, 10, W, 11, font="Inter", ls=3, color="#5E6A7A")], (W, 16)),
    ]
    for i, (key, name, style, els, box) in enumerate(combos):
        colors = sorted({e.get("color") or e.get("fill") for e in els if (e.get("color") or e.get("fill"))})
        asset(f"text-{key}", name, S, els, box, style, ["typography", style], colors, featured=i < 8,
              desc="Editable text composition — replace the words, change fonts and colours, or ungroup to move each line.")


# ---------------------------------------------------------------- backgrounds & effects
def build_backgrounds():
    S = "backgrounds"
    W, H = 210, 297
    bgs = [
        ("ivory", "Ivory paper", "minimal", [R(0, 0, W, H, fill=IVORY), P("grain", 0, 0, W, H, color="#C9BFAE", scale=4, density=0.35, seed=3, op=0.5, name="Paper grain")], [IVORY]),
        ("soft-sand", "Soft sand", "neutral", [R(0, 0, W, H, fill=SAND)], [SAND]),
        ("ink-night", "Ink night", "luxury", [R(0, 0, W, H, fill=INK), P("grain", 0, 0, W, H, color="#FFFFFF", scale=4, density=0.2, seed=9, op=0.15, name="Fine grain")], [INK]),
        ("cobalt", "Cobalt", "modern", [R(0, 0, W, H, fill=COBALT)], [COBALT]),
        ("blush", "Blush", "soft", [R(0, 0, W, H, fill=BLUSH)], [BLUSH]),
        ("color-block-1", "Colour block", "colour-block", [R(0, 0, W, H, fill=CREAM), R(0, H * 0.62, W, H * 0.38, fill=TERRA), R(W * 0.68, 0, W * 0.32, H * 0.62, fill=MARIGOLD)], [CREAM, TERRA, MARIGOLD]),
        ("color-block-2", "Split block", "colour-block", [R(0, 0, W / 2, H, fill=NAVY), R(W / 2, 0, W / 2, H, fill=SAND)], [NAVY, SAND]),
        ("arches", "Arches", "abstract", [R(0, 0, W, H, fill=CREAM), G(ARCH.split(" M28")[0], 20, 120, 80, 177, fill=TERRA, op=0.85, name="Arch"), G(ARCH.split(" M28")[0], 110, 160, 80, 137, fill=SAGE, op=0.85, name="Arch")], [CREAM, TERRA, SAGE]),
        ("blobs", "Organic blobs", "abstract", [R(0, 0, W, H, fill=IVORY), G(blob_path(4), -30, -30, 140, 130, fill=BLUSH, name="Blob"), G(blob_path(8), 110, 190, 130, 130, fill="#DCE6DA", name="Blob")], [IVORY, BLUSH]),
        ("geometric", "Geometric shapes", "geometric", [R(0, 0, W, H, fill="#F3F5F8"), R(140, -20, 100, 100, fill=COBALT, shape="ellipse"), R(-20, 220, 90, 90, fill=MARIGOLD), R(150, 240, 40, 40, fill=INK, shape="triangle")], [COBALT, MARIGOLD, INK]),
        ("botanical", "Botanical corners", "botanical", [R(0, 0, W, H, fill=IVORY), G(MONSTERA, -20, -18, 80, 80, fill=FOREST, rot=20, op=0.9), G(FERN, 160, 220, 60, 90, fill=SAGE, rot=-30)], [IVORY, FOREST, SAGE]),
        ("botanical-pattern", "Leaf repeat", "botanical", [P("motif", 0, 0, W, H, color=SAGE, bg=IVORY, scale=22, density=0.8, angle=20, motif=leaf_path(False), name="Leaf pattern")], [IVORY, SAGE]),
        ("vintage", "Vintage paper", "vintage", [R(0, 0, W, H, fill="#EADBC0"), P("grain", 0, 0, W, H, color="#8A6A3A", scale=3, density=0.45, seed=21, op=0.35, name="Aged grain"), R(8, 8, W - 16, H - 16, fill=None, stroke="#8A6A3A", sw=0.6)], ["#EADBC0"]),
        ("linen", "Linen texture", "texture", [R(0, 0, W, H, fill="#EFEAE0"), P("grid", 0, 0, W, H, color="#D8D0C2", scale=1.6, lw=0.12, op=0.7, name="Linen weave")], ["#EFEAE0"]),
        ("canvas", "Canvas texture", "texture", [R(0, 0, W, H, fill="#F2EEE6"), P("crosshatch", 0, 0, W, H, color="#DDD5C7", scale=2.2, lw=0.1, op=0.6, name="Canvas weave")], ["#F2EEE6"]),
        ("luxury-frame", "Luxury frame", "luxury", [R(0, 0, W, H, fill=INK), R(10, 10, W - 20, H - 20, fill=None, stroke=GOLD, sw=0.5), R(13, 13, W - 26, H - 26, fill=None, stroke=GOLD, sw=0.25)], [INK, GOLD]),
        ("kerala-kasavu", "Kerala kasavu", "kerala", [R(0, 0, W, H, fill="#FBF6E9"), R(0, H - 34, W, 22, fill=GOLD), R(0, H - 10, W, 3, fill=GOLD), R(0, H - 40, W, 2, fill=GOLD)], ["#FBF6E9", GOLD]),
        ("kerala-palms", "Kerala backwaters", "kerala", [R(0, 0, W, H, fill="#EAF1EC"), G(WAVES, 0, 230, W, 50, fill=TEAL, op=0.5), G(PALM, 140, 150, 70, 100, fill=FOREST), G(BOAT, 30, 236, 60, 30, fill=INK, op=0.8)], ["#EAF1EC", TEAL, FOREST]),
        ("festival", "Festival lights", "festive", [R(0, 0, W, H, fill=PLUM), G(BUNTING, 0, 0, W, 40, fill=MARIGOLD), P("dots", 0, 40, W, H - 40, color=MARIGOLD, scale=14, density=0.18, op=0.4, name="Light dots")], [PLUM, MARIGOLD]),
        ("seasonal-winter", "Winter", "seasonal", [R(0, 0, W, H, fill="#EEF3F8"), P("motif", 0, 0, W, H, color="#C9D6E6", scale=24, density=0.5, motif=star_path(6, 0.3), name="Snow")], ["#EEF3F8"]),
        ("dark-luxury", "Dark luxury", "luxury", [R(0, 0, W, H, fill="#14110F"), P("diagonal", 0, 0, W, H, color=GOLD, scale=8, density=0.08, op=0.25, name="Fine lines")], ["#14110F", GOLD]),
        ("artistic", "Brush strokes", "artistic", [R(0, 0, W, H, fill=IVORY), G(SWASH, -10, 30, 230, 80, fill=None, stroke=MARIGOLD, sw=6, op=0.8), G(SWASH, -10, 180, 230, 80, fill=None, stroke=COBALT, sw=4, rot=180, op=0.7)], [IVORY, MARIGOLD, COBALT]),
    ]
    for i, (key, name, style, els, colors) in enumerate(bgs):
        asset(f"bg-{key}", name, S, els, (W, H), style, ["background", style], colors, kind="background", placement="background", featured=i < 6,
              desc="Full-page background — inserted behind your design, stretched to the bleed edge. Each layer stays editable.")


def build_effects():
    S = "effects"
    W, H = 120, 120
    fx = [
        ("paper-grain", "Paper texture", "texture", P("grain", 0, 0, W, H, color="#8C7B63", scale=4, density=0.35, seed=5, op=0.35)),
        ("fine-grain", "Fine grain", "texture", P("grain", 0, 0, W, H, color=INK, scale=3, density=0.25, seed=13, op=0.2)),
        ("noise", "Noise", "texture", P("grain", 0, 0, W, H, color=INK, scale=2.4, density=0.6, seed=17, op=0.25)),
        ("minimal-grid", "Minimal grid", "grid", P("grid", 0, 0, W, H, color="#C9CED6", scale=10, lw=0.15)),
        ("fine-lines", "Fine-line pattern", "lines", P("stripes", 0, 0, W, H, color=INK, scale=3, density=0.12, op=0.5)),
        ("halftone", "Halftone", "dots", P("halftone", 0, 0, W, H, color=INK, scale=4, density=0.9)),
        ("dotted", "Dotted", "dots", P("dots", 0, 0, W, H, color=INK, scale=6, density=0.4)),
        ("striped", "Striped", "lines", P("stripes", 0, 0, W, H, color=COBALT, scale=10, density=0.8)),
        ("checkerboard", "Checkerboard", "geometric", P("checker", 0, 0, W, H, color=INK, scale=12, density=1)),
        ("crosshatch", "Crosshatch", "lines", P("crosshatch", 0, 0, W, H, color=INK, scale=6, lw=0.2, op=0.6)),
        ("abstract-lines", "Abstract lines", "lines", P("waves", 0, 0, W, H, color=COBALT, scale=10, density=0.6, lw=0.35)),
        ("geometric-repeat", "Geometric repetition", "geometric", P("triangles", 0, 0, W, H, color=MARIGOLD, scale=12, density=0.8)),
        ("organic-forms", "Organic forms", "organic", P("scales", 0, 0, W, H, color=SAGE, scale=12, density=0.9, lw=0.35)),
    ]
    for i, (key, name, style, el) in enumerate(fx):
        el["name"] = f"user:{name}"
        asset(f"fx-{key}", name, S, [el], (W, H), style, ["effect", "texture", style], [el["color"]], kind="pattern", featured=i < 4,
              desc="Configurable effect — change colour, scale, density, angle and opacity in the properties panel.")
    asset("fx-color-blocks", "Soft colour blocks", S, [R(0, 0, 70, 90, fill=BLUSH, op=0.8), R(40, 40, 80, 80, fill="#DCE6DA", op=0.8)], (120, 120), "colour-block", ["effect"], [BLUSH])
    asset("fx-editorial-frame", "Editorial framing", S, [R(0, 0, 120, 120, fill=None, stroke=INK, sw=0.4), R(4, 4, 112, 112, fill=None, stroke=INK, sw=0.2)], (120, 120), "editorial", ["frame"], [INK])


# ---------------------------------------------------------------- brutalist & geometric, symbols & shapes
def build_brutalist():
    S = "brutalist"
    items = [
        ("block-heavy", "Heavy block", [R(0, 0, 80, 50, fill=INK)], (80, 50)),
        ("block-offset", "Offset blocks", [R(10, 10, 70, 50, fill=MARIGOLD), R(0, 0, 70, 50, fill=None, stroke=INK, sw=1.2)], (80, 60)),
        ("bar-stack", "Bar stack", [R(0, i * 9, 80 - i * 14, 6, fill=INK) for i in range(5)], (80, 42)),
        ("asymmetric", "Asymmetric structure", [R(0, 0, 30, 70, fill=INK), R(34, 30, 46, 40, fill=COBALT), R(34, 0, 20, 26, fill=MARIGOLD)], (80, 70)),
        ("oversized-number", "Oversized numeral", [T("27", 0, 0, 80, 200, font="Bebas Neue", binding="yearEnd", color=INK, ls=-4, name="Year end"), R(0, 62, 80, 8, fill=MARIGOLD)], (80, 72)),
        ("grid-modules", "Grid modules", [R((i % 4) * 20, (i // 4) * 20, 18, 18, fill=[INK, COBALT, MARIGOLD, "#E2E6EC"][(i * 7) % 4]) for i in range(12)], (78, 58)),
        ("circles-squares", "Circles & squares", [R(0, 0, 40, 40, fill=COBALT, shape="ellipse"), R(40, 0, 40, 40, fill=INK), R(0, 40, 40, 40, fill=MARIGOLD), R(40, 40, 40, 40, fill=ROSE, shape="ellipse")], (80, 80)),
        ("triangles", "Triangle field", [R((i % 4) * 20, (i // 4) * 20, 20, 20, fill=[INK, MARIGOLD][i % 2], shape="triangle", rot=(i % 2) * 180) for i in range(8)], (80, 40)),
        ("polygons", "Polygon cluster", [R(0, 10, 36, 36, fill=TEAL, shape="polygon", sides=6), R(28, 0, 30, 30, fill=MARIGOLD, shape="polygon", sides=5), R(44, 26, 36, 36, fill=INK, shape="polygon", sides=8)], (80, 62)),
        ("diagonal", "Diagonal bars", [R(-10, 10 + i * 14, 110, 7, fill=[INK, COBALT, MARIGOLD][i % 3], rot=-18) for i in range(4)], (90, 70)),
        ("layered", "Layered geometry", [R(0, 0, 60, 60, fill=COBALT), R(16, 16, 60, 60, fill=None, stroke=INK, sw=1), R(32, 32, 40, 40, fill=MARIGOLD, shape="ellipse")], (76, 76)),
        ("architectural", "Architectural forms", [G(ARCH.split(" M28")[0], 0, 0, 36, 60, fill=INK), G(ARCH.split(" M28")[0], 40, 16, 36, 44, fill=TERRA), R(0, 60, 76, 4, fill=INK)], (76, 64)),
        ("bold-lines", "Bold line composition", [R(0, i * 8, 80, 2.5, fill=INK) for i in range(6)] + [R(56, 0, 24, 44, fill=COBALT)], (80, 44)),
        ("swiss", "Swiss composition", [R(0, 0, 50, 50, fill=ROSE, shape="ellipse"), LINE(0, 58, 80, INK, 0.6), LINE(0, 62, 80, INK, 0.6), T("FORM FOLLOWS", 0, 64, 80, 9, font="Inter", weight="bold", align="left", ls=2), T("FUNCTION", 0, 69, 80, 9, font="Inter", weight="bold", align="left", ls=2)], (80, 74)),
        ("poster-element", "Experimental poster", [R(0, 0, 80, 100, fill=MARIGOLD), R(10, 14, 50, 50, fill=INK, shape="ellipse"), T("NEW", 30, 60, 50, 54, font="Bebas Neue", align="right"), T("YEAR", 30, 76, 50, 54, font="Bebas Neue", align="right")], (80, 100)),
        ("rings-block", "Rings & block", [R(0, 0, 80, 40, fill=INK), G(rings_path(3, 48, 8), 46, 6, 28, 28, fill=MARIGOLD)], (80, 40)),
        ("checker-strip", "Checker strip", [P("checker", 0, 0, 80, 16, color=INK, scale=8, density=1)], (80, 16)),
        ("arc-stack", "Arc stack", [G(arc_band(44, 10), 0, 0, 60, 60, fill=c, rot=k * 90) for k, c in enumerate([INK, COBALT, MARIGOLD])], (60, 60)),
    ]
    for i, (key, name, els, box) in enumerate(items):
        colors = sorted({e.get("fill") or e.get("color") for e in els if (e.get("fill") or e.get("color"))})
        asset(f"geo-{key}", name, S, els, box, "brutalist" if i % 2 == 0 else "geometric", ["brutalist", "geometric", "graphic"], colors, featured=i < 6,
              desc="Editable graphic composition — every block, line and shape can be recoloured, resized or ungrouped.")


def build_symbols():
    S = "symbols"
    basics = [("circle", "Circle", R(0, 0, 40, 40, fill=INK, shape="ellipse")), ("oval", "Oval", R(0, 0, 50, 30, fill=INK, shape="ellipse")),
              ("rectangle", "Rectangle", R(0, 0, 50, 30, fill=INK)), ("rounded", "Rounded rectangle", R(0, 0, 50, 30, fill=INK, radius=6)),
              ("square", "Square", R(0, 0, 40, 40, fill=INK)), ("triangle", "Triangle", R(0, 0, 40, 36, fill=INK, shape="triangle")),
              ("polygon", "Hexagon", R(0, 0, 40, 40, fill=INK, shape="polygon", sides=6)), ("star", "Star", R(0, 0, 40, 40, fill=INK, shape="star", sides=5)),
              ("diamond", "Diamond", G(regular_path(4), 0, 0, 40, 40, fill=INK, name="Diamond")), ("arc", "Arc", G(arc_band(46, 8), 0, 0, 40, 40, fill=INK, name="Arc")),
              ("line", "Line", LINE(0, 0, 50, INK, 0.5)), ("arrow", "Arrow", R(0, 0, 50, 20, fill=INK, shape="arrow"))]
    for key, name, el in basics:
        el["name"] = f"user:{name}"
        asset(f"shape-{key}", name, S, [el], (el["width"], max(1, el["height"])), "basic", ["shape", "basic"], [INK], featured=key in ("circle", "rounded", "star"),
              desc="Basic shape — fill, outline, colour, opacity, size and rotation are all editable.")
    creative = [("blob-1", "Organic blob", blob_path(1)), ("blob-2", "Soft blob", blob_path(2, 10, 0.2)), ("blob-3", "Pebble", blob_path(5, 6, 0.18)),
                ("blob-4", "Freeform", blob_path(11, 9, 0.35)), ("wavy", "Wavy band", WAVES), ("arch", "Arch", ARCH.split(" M28")[0]),
                ("rings", "Geometric rings", rings_path(3, 48, 7)), ("layered-circles", "Layered circles", circle_path(38, 50, 30) + circle_path(62, 50, 30)),
                ("irregular", "Irregular polygon", poly_path([(10, 20), (60, 6), (94, 40), (80, 90), (30, 84), (6, 56)])), ("frame-oval", "Oval frame", ellipse_path(50, 50, 46, 34) + ellipse_path(50, 50, 40, 28)),
                ("frame-arch", "Arch frame", ARCH), ("ring", "Ring", circle_path(50, 50, 46) + circle_path(50, 50, 38))]
    for key, name, path in creative:
        asset(f"shape-{key}", name, S, [G(path, 0, 0, 40, 40, fill=COBALT if "blob" in key else INK, name=name)], (40, 40), "creative", ["shape", "organic"], [COBALT])
    symbols = [("stars", "Stars", star_path(5, 0.45)), ("star-4", "Four-point star", star_path(4, 0.35)), ("hearts", "Heart", HEART), ("flower", "Flower", flower_path(5, 8, 34, 14, 8)),
               ("sun", "Sun", SUN), ("moon", "Moon", MOON), ("leaf", "Leaf", leaf_path()), ("cloud", "Cloud", CLOUD), ("plane", "Plane", PLANE), ("pin", "Pin", PIN),
               ("house", "Home", HOUSE), ("people", "Family", PEOPLE), ("balloon", "Balloon", BALLOON), ("gift", "Gift", GIFT), ("sparkle", "Sparkle", SPARKLE),
               ("snowflake", "Snowflake", star_path(6, 0.25)), ("diya", "Diya", DIYA), ("lotus", "Lotus", LOTUS)]
    for key, name, path in symbols:
        asset(f"sym-{key}", name, S, [G(path, 0, 0, 24, 24, fill=INK, name=name)], (24, 24), "symbol", ["symbol", key], [INK],
              desc="Symbol — recolour and resize freely.")


# ---------------------------------------------------------------- patterns
def build_patterns():
    S = "patterns"
    W, H = 120, 120
    pats = [
        ("geo-dots", "Polka dots", "geometric", "dots", COBALT, IVORY, 10, 0.5, 0, None),
        ("fine-dots", "Fine dots", "minimal", "dots", INK, None, 5, 0.3, 0, None),
        ("lines", "Repeating lines", "lines", "stripes", INK, None, 6, 0.25, 0, None),
        ("bold-stripes", "Bold stripes", "lines", "stripes", MARIGOLD, IVORY, 16, 1, 90, None),
        ("diagonal-stripes", "Diagonal stripes", "lines", "diagonal", ROSE, BLUSH, 12, 0.7, 0, None),
        ("checker", "Checkerboard", "geometric", "checker", INK, "#FFFFFF", 14, 1, 0, None),
        ("grid", "Grid paper", "minimal", "grid", "#9AA7B8", IVORY, 8, 0.5, 0, None),
        ("crosshatch", "Crosshatch", "lines", "crosshatch", INK, None, 8, 0.5, 0, None),
        ("waves", "Waves", "organic", "waves", TEAL, "#EAF1EC", 12, 0.6, 0, None),
        ("chevron", "Chevron", "retro", "chevron", TERRA, CREAM, 14, 0.8, 0, None),
        ("triangles", "Triangles", "scandinavian", "triangles", SAGE, IVORY, 14, 0.8, 0, None),
        ("circles", "Circles", "retro", "circles", MARIGOLD, NAVY, 14, 0.8, 0, None),
        ("diamonds", "Diamonds", "luxury", "diamonds", GOLD, INK, 12, 0.7, 0, None),
        ("halftone", "Halftone", "contemporary", "halftone", INK, None, 6, 0.9, 30, None),
        ("plus", "Plus signs", "scandinavian", "plus", INK, "#F3F5F8", 10, 0.6, 0, None),
        ("scales", "Scales", "organic", "scales", TEAL, None, 12, 0.9, 0, None),
        ("leaves", "Leaf repeat", "botanical", "motif", FOREST, "#EEF2EA", 18, 0.9, 25, leaf_path(False)),
        ("flowers", "Floral repeat", "floral", "motif", ROSE, BLUSH, 18, 0.8, 0, flower_path(5, 8, 34, 14, 8)),
        ("paisley", "Paisley", "indian", "motif", TERRA, CREAM, 20, 0.85, 0, PAISLEY),
        ("kolam", "Kolam", "kerala", "motif", "#FFFFFF", TERRA, 20, 0.85, 0, mandala_path(((8, 8, 16, 5),), 5)),
        ("kasavu", "Kasavu stripes", "kerala", "stripes", GOLD, "#FBF6E9", 20, 0.25, 0, None),
        ("border", "Decorative border", "border", "triangles", GOLD, None, 8, 0.6, 0, None),
        ("ornamental", "Luxury ornament", "luxury", "motif", GOLD, INK, 22, 0.8, 0, mandala_path(((8, 6, 18, 6), (8, 26, 14, 4)), 4)),
        ("artistic", "Artistic repeat", "artistic", "motif", PLUM, "#F4EEF3", 16, 0.8, 15, SPARKLE),
        ("brutal-checker", "Brutalist checker", "brutalist", "checker", INK, MARIGOLD, 24, 1, 12, None),
        ("vintage-dots", "Vintage dots", "vintage", "dots", "#8A6A3A", "#EADBC0", 9, 0.55, 45, None),
    ]
    for i, (key, name, style, kind, color, bg, scale, density, angle, motif) in enumerate(pats):
        el = P(kind, 0, 0, W, H, color=color, bg=bg, scale=scale, density=density, angle=angle, motif=motif, name=name)
        asset(f"pat-{key}", name, S, [el], (W, H), style, ["pattern", style], [c for c in (color, bg) if c], kind="pattern", featured=i < 8,
              desc="Pattern element — use as a background or a shape fill; change scale, spacing, angle and colours.")


# ---------------------------------------------------------------- reusable layout compositions (page-sized)
def build_compositions():
    S = "compositions"
    W, H = 210, 297
    m = 14
    comps = [
        ("year-full-photo", "Big year + full photo", "editorial", [IMG(0, 0, W, H), YEAR(m, 20, W - 2 * m, 180, font="Bebas Neue", color="#FFFFFF", ls=-2)]),
        ("headline-grid", "Editorial headline + grid", "editorial", [T("January", m, 24, W - 2 * m, 64, font="Playfair Display", binding="monthName", align="left", name="Month"),
                                                                    LINE(m, 52, W - 2 * m, INK, 0.4), GRID(m, 160, W - 2 * m, 120, font="Inter", size=13)]),
        ("collage-grid", "Photo collage + minimal grid", "photography", [IMG(m, m, 120, 130), IMG(m + 124, m, W - 2 * m - 124, 63), IMG(m + 124, m + 67, W - 2 * m - 124, 63),
                                                                        GRID(m, 170, W - 2 * m, 112, font="DM Sans", size=11, lines="#E2E6EC")]),
        ("brutalist-number", "Brutalist number + geometry", "brutalist", [R(0, 0, W, H, fill=MARIGOLD), R(0, 0, W, 150, fill=INK), T("27", -6, 10, W, 380, font="Bebas Neue", binding="yearEnd", color=MARIGOLD, name="Year end"),
                                                                          GRID(m, 170, W - 2 * m, 112, font="Bebas Neue", size=16, color=INK, weekend=INK)]),
        ("botanical-elegant", "Botanical + elegant type", "botanical", [R(0, 0, W, H, fill=IVORY), G(MONSTERA, -26, -20, 100, 100, fill=FOREST, rot=25, op=0.9), G(FERN, 170, 10, 50, 90, fill=SAGE, rot=-20),
                                                                         T("January", 0, 112, W, 54, font="Cormorant Garamond", weight="bold", binding="monthName", color=FOREST, name="Month"),
                                                                         GRID(m + 10, 150, W - 2 * m - 20, 125, font="Cormorant Garamond", size=14, color=FOREST, weekend=TERRA)]),
        ("family-birthdays", "Family photos + birthdays", "family", [IMG(m, m, (W - 2 * m - 4) / 2, 110, radius=4), IMG(m + (W - 2 * m + 4) / 2, m, (W - 2 * m - 4) / 2, 110, radius=4),
                                                                     T("Birthdays this month", m, 130, W - 2 * m, 12, font="Inter", weight="bold", align="left", color=ROSE),
                                                                     GRID(m, 146, W - 2 * m, 136, font="Inter", size=12, align="topLeft", lines="#E2E6EC", marker="rounded")]),
        ("abstract-modern", "Abstract shapes + modern calendar", "modern", [R(0, 0, W, H, fill="#F3F5F8"), G(blob_path(3), 100, -40, 150, 150, fill=COBALT), R(-30, 90, 90, 90, fill=MARIGOLD, shape="ellipse"),
                                                                            T("January", m, 40, 150, 56, font="Poppins", weight="bold", binding="monthName", align="left", name="Month"),
                                                                            GRID(m, 170, W - 2 * m, 112, font="Poppins", size=12)]),
        ("wide-photo-compact", "Full-width photo + compact calendar", "photography", [IMG(0, 0, W, 190), T("January", m, 200, 100, 30, font="Inter", weight="bold", binding="monthName", align="left", name="Month"),
                                                                                     GRID(110, 198, W - 110 - m, 85, font="Inter", size=9)]),
        ("luxury-minimal", "Luxury type + minimal decor", "luxury", [R(0, 0, W, H, fill=INK), R(m, m, W - 2 * m, H - 2 * m, fill=None, stroke=GOLD, sw=0.4),
                                                                     T("JANUARY", 0, 40, W, 34, font="Cinzel", binding="monthName", upper=True, ls=10, color=GOLD, name="Month"),
                                                                     G(DIVIDER, 75, 60, 60, 6, fill=None, stroke=GOLD, sw=0.4), IMG(40, 76, 130, 90),
                                                                     GRID(28, 180, W - 56, 96, font="Cormorant Garamond", size=13, color="#F3EBDD", weekend=GOLD)]),
        ("multi-photo-editorial", "Multi-photo editorial", "editorial", [IMG(m, m, 110, 150), IMG(m + 114, m, W - 2 * m - 114, 73), IMG(m + 114, m + 77, W - 2 * m - 114, 73),
                                                                         T("01", m, 170, 40, 60, font="Playfair Display", align="left"), T("January", m + 30, 176, 120, 24, font="Playfair Display", binding="monthName", align="left", name="Month"),
                                                                         GRID(m, 200, W - 2 * m, 82, font="Inter", size=10)]),
        ("asymmetric-magazine", "Asymmetric magazine", "editorial", [IMG(70, 0, W - 70, 200), T("JAN", m, 24, 60, 70, font="Bebas Neue", binding=None, align="left"), T("2027", m, 50, 60, 16, font="Inter", weight="bold", binding="year", align="left", color=COBALT, name="Year"),
                                                                     GRID(m, 208, W - 2 * m, 76, font="Inter", size=10)]),
        ("split-page", "Split page", "modern", [R(0, 0, W / 2, H, fill=NAVY), IMG(W / 2, 0, W / 2, H / 2), T("January", 10, 30, W / 2 - 20, 40, font="DM Serif Display", binding="monthName", color="#FFFFFF", align="left", name="Month"),
                                                GRID(W / 2 + 6, H / 2 + 10, W / 2 - 16, 120, font="Inter", size=10, color=NAVY), T("Make every month meaningful.", 10, 60, W / 2 - 20, 12, font="Inter", color="#FFFFFF", align="left", lines=2, lh=1.3)]),
        ("layered-text-graphic", "Layered text & graphic", "artistic", [R(0, 0, W, H, fill=BLUSH), G(flower_path(6, 12, 34, 12, 9), 50, 30, 110, 110, fill=ROSE, op=0.35),
                                                                        T("January", 0, 70, W, 64, font="Great Vibes", binding="monthName", color=PLUM, name="Month"), GRID(m, 170, W - 2 * m, 112, font="Lora", size=12, color=PLUM, weekend=ROSE)]),
        ("pattern-monthly", "Pattern-based month", "pattern", [P("motif", 0, 0, W, 140, color=TERRA, bg=CREAM, scale=20, density=0.85, motif=PAISLEY, name="Paisley band"),
                                                               R(40, 40, 130, 60, fill="#FFFFFF"), T("January", 40, 52, 130, 40, font="Playfair Display", binding="monthName", color=TERRA, name="Month"),
                                                               GRID(m, 160, W - 2 * m, 122, font="Inter", size=12, color=INK, weekend=TERRA)]),
        ("polaroid", "Polaroid memories", "photography", [R(0, 0, W, H, fill="#EFEAE0"), R(24, 20, 100, 116, fill="#FFFFFF", rot=-4), IMG(30, 26, 88, 88, name="Polaroid photo"),
                                                          R(96, 50, 100, 116, fill="#FFFFFF", rot=5), IMG(102, 56, 88, 88, name="Polaroid photo"), T("Summer 2027", 100, 145, 90, 20, font="Caveat", rot=5, color=INK),
                                                          GRID(m, 180, W - 2 * m, 104, font="Caveat", size=16)]),
        ("kerala-heritage", "Kerala heritage month", "kerala", [R(0, 0, W, H, fill="#FBF6E9"), R(0, 0, W, 10, fill=GOLD), IMG(m, 22, W - 2 * m, 120, mask="arch"),
                                                                T("January", 0, 146, W, 34, font="Cinzel", weight="bold", binding="monthName", color=GOLD, name="Month"),
                                                                GRID(m, 172, W - 2 * m, 108, font="Cormorant Garamond", size=13, color="#3A2A10", weekend=TERRA), R(0, H - 10, W, 10, fill=GOLD)]),
    ]
    for i, (key, name, style, els) in enumerate(comps):
        colors = sorted({e.get("fill") or e.get("color") for e in els if isinstance(e.get("fill") or e.get("color"), str)})
        asset(f"comp-{key}", name, S, els, (W, H), style, ["layout", "composition", style], colors, kind="composition", placement="page", featured=i < 6,
              compat=["calendar"], desc="Reusable page layout — photo frames, text and the calendar grid stay individually editable. Scales to your page size.")


def build_mockups():
    S = "mockups"
    scenes = [("wall", "Wall calendar", "interior"), ("spiral", "Spiral-bound wall", "product"), ("hanging", "Hanging calendar", "product"),
              ("desk", "Desk calendar", "lifestyle"), ("poster", "Interior wall frame", "interior"), ("card", "Greeting card", "product"),
              ("flatlay", "Flat-lay", "lifestyle"), ("gift", "Gift presentation", "packaging")]
    for key, name, style in scenes:
        ASSETS.append({"key": f"mock-{key}", "name": name, "description": "Presentation preview only — never part of the print file.", "collection": S,
                       "asset_type": "mockup", "style": style, "tags": ["mockup", style], "colors": [], "compatibility": [], "is_featured": key in ("wall", "desk"),
                       "data": {"scene": key}})


def main():
    build_number_styles()
    build_text_combos()
    build_backgrounds()
    build_effects()
    build_vectors()
    build_brutalist()
    build_symbols()
    build_patterns()
    build_compositions()
    build_mockups()
    for i, a in enumerate(ASSETS):
        a["sort_order"] = i
    keys = [a["key"] for a in ASSETS]
    assert len(keys) == len(set(keys)), "duplicate asset keys"
    OUT.write_text(json.dumps({"formatVersion": 1, "assets": ASSETS}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    counts: dict[str, int] = {}
    for a in ASSETS:
        counts[a["collection"]] = counts.get(a["collection"], 0) + 1
    print(f"wrote {OUT.relative_to(ROOT)}: {len(ASSETS)} assets {counts} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
