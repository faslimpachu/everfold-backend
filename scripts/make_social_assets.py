"""EVERFOLD social media kit: profile photos, cover/banner images and Instagram highlight covers.

Uses the brand marks in apps/web/public/brand (navy #182B3A, gold #B49A68, paper) unaltered, apart from
a reversed symbol for dark grounds, and the real 2027 collection renders for the calendar line-ups.
Every cover keeps its words and calendars inside the area each platform always shows (avatar overlaps,
mobile crops and YouTube's all-devices safe area are listed per file below).

    PYTHONPATH=<dir with PyMuPDF> python scripts/make_social_assets.py      -> docs/brand/social/
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

from make_ad_video import BRAND, ROOT, SANS, SANS_B, SERIF, clamp, fit, mock, page_src, put, text, text_mask

OUT = ROOT / "docs" / "brand" / "social"
NAVY, GOLD, PAPER, CREAM = (24, 43, 58), (180, 154, 104), (244, 241, 236), (247, 247, 243)
GOLD_DEEP, MUTED = (140, 116, 72), (92, 104, 114)


# ---------------------------------------------------------------- marks
@lru_cache(None)
def svg(name_or_markup, width):
    import fitz

    if name_or_markup.lstrip().startswith("<svg"):
        doc = fitz.open(stream=name_or_markup.encode(), filetype="svg")
    else:
        doc = fitz.open(str(BRAND / name_or_markup))
    page = doc[0]
    z = width / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=True)
    return Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)


def symbol(width, reverse=False):
    markup = (BRAND / "everfold-symbol.svg").read_text(encoding="utf-8")
    if reverse:  # page in cream, "e" in navy, gold fold unchanged
        markup = markup.replace('fill="#182B3A"', 'fill="@P"').replace('fill="#F7F7F3"', 'fill="#182B3A"').replace("@P", "#F7F7F3")
    return svg(markup, width)


# ---------------------------------------------------------------- profile photos
def profile(size, reverse=False):
    bg = NAVY if reverse else PAPER
    cv = Image.new("RGBA", (size, size), bg + (255,))
    put(cv, symbol(int(size * 0.6), reverse), size / 2, size / 2)  # corners stay inside the circular crop
    return cv


# ---------------------------------------------------------------- covers
LINEUP = [("twelve-months-of-us", "cover"), ("golden-hours", "cover"), ("riviera", "cover"), ("twenty-seven", "cover")]
Z_ORDER = [0, 3, 2, 1]  # outer calendars first, the landscape family calendar in front


def lineup(cv, x0, x1, shelf, ph):
    """Desk calendars standing on a shelf at y=shelf, fitted between x0 and x1; ph = portrait page height."""
    items = []
    for slug, page in LINEUP:
        src = page_src(slug, page)
        portrait = src.height > src.width
        h = ph if portrait else ph * 0.74
        items.append([slug, page, h, h * src.width / src.height])
    overlap = 0.16
    total = sum(w for *_, w in items) - overlap * sum(w for *_, w in items[1:])
    s = min(1.0, (x1 - x0) / total)
    for it in items:
        it[2] *= s
        it[3] *= s
    total *= s
    xs, x = [], x0 + (x1 - x0 - total) / 2
    for i, (_, _, _, w) in enumerate(items):
        xs.append(x + w / 2)
        x += w * (1 - overlap) if i < len(items) - 1 else w
    for i in Z_ORDER:
        slug, page, h, w = items[i]
        h = int(h)
        m = mock(slug, page, h)
        pad, top = int(h * 0.10), int(h * 0.05)
        cy = shelf - (pad + top + h) + m.height / 2
        put(cv, m, xs[i], cy)


def fold(cv, size):
    """The logo's folded corner, top-right of the canvas."""
    w = cv.width
    d = ImageDraw.Draw(cv)
    d.polygon([(w - size, 0), (w, size), (w - size, size)], fill=GOLD + (255,))
    d.polygon([(w - size, 0), (w, 0), (w, size)], fill=NAVY + (255,))


def cover(w, h, safe, headline=("A year worth", "keeping."), dark=False, text_share=0.46, fold_size=None):
    sx0, sy0, sx1, sy1 = safe
    sw, sh = sx1 - sx0, sy1 - sy0
    bg, ink, sub_c = (NAVY, CREAM, (190, 198, 204)) if dark else (PAPER, NAVY, MUTED)
    cv = Image.new("RGBA", (w, h), bg + (255,))
    # shelf: a slightly deeper band under the calendars
    shelf = sy0 + sh * 0.9
    ImageDraw.Draw(cv).rectangle((0, shelf, w, h), fill=tuple(int(c * 0.955) for c in bg) + (255,))
    # text block, vertically centred in the safe area
    tx = sx0 + sw * 0.01
    tw = sw * text_share
    k_size = max(12, int(sh * 0.05))
    h_size = fit(max(headline, key=len), SERIF, int(sh * (0.22 if len(headline) > 1 else 0.3)), tw)
    s_size = max(12, int(sh * 0.058))
    sub = "Personalised desk calendars, designed by you."
    s_size = fit(sub, SANS, s_size, tw)
    wm_w = int(min(tw * 0.42, sh * 0.42))
    wm = svg("everfold-wordmark-reverse.svg" if dark else "everfold-wordmark.svg", wm_w)
    gap = sh * 0.05
    lh = h_size * 1.02
    block = wm.height + gap * 1.2 + k_size * 1.4 + gap * 0.5 + lh * len(headline) + gap * 0.6 + s_size * 1.3
    y = sy0 + (sh - block) / 2
    put(cv, wm, tx, y, anchor="lt")
    y += wm.height + gap * 1.2
    text(cv, "THE 2027 COLLECTION", SANS_B, k_size, GOLD_DEEP if not dark else GOLD, tx, y + k_size * 0.7, anchor="lm", tracking=k_size * 0.28)
    y += k_size * 1.4 + gap * 0.5
    for line in headline:
        text(cv, line, SERIF, h_size, ink, tx, y + lh / 2, anchor="lm")
        y += lh
    y += gap * 0.6
    text(cv, sub, SANS, s_size, sub_c, tx, y + s_size * 0.65, anchor="lm")
    # calendars
    lx0 = sx0 + sw * (text_share + 0.03)
    lineup(cv, lx0, sx1, shelf, sh * 0.74)
    if fold_size:
        fold(cv, fold_size)
    return cv


# ---------------------------------------------------------------- Instagram highlight covers
SS = 3  # supersample icons for smooth strokes


def icon_canvas(size):
    return Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))


def finish(im, size):
    return im.resize((size, size), Image.LANCZOS)


def ic_calendar(size, col):
    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    d.rounded_rectangle((s * 0.16, s * 0.24, s * 0.84, s * 0.84), radius=s * 0.08, outline=col, width=lw)
    d.line((s * 0.16, s * 0.42, s * 0.84, s * 0.42), fill=col, width=lw)
    for x in (0.34, 0.66):
        d.rounded_rectangle((s * x - lw / 2, s * 0.14, s * x + lw / 2, s * 0.32), radius=lw / 2, fill=col)
    f = text_mask("27", SANS_B, int(size * 0.26) * SS)
    lay = Image.new("RGBA", f.size, col)
    lay.putalpha(f)
    im.alpha_composite(lay, (int(s / 2 - f.width / 2), int(s * 0.63 - f.height / 2)))
    return finish(im, size)


def ic_heart(size, col):
    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    import math

    pts = []
    for i in range(200):
        t = 2 * math.pi * i / 200
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((s / 2 + x * s * 0.021, s * 0.47 - y * s * 0.021))
    d.line(pts + [pts[0]], fill=col, width=lw, joint="curve")
    return finish(im, size)


def ic_home(size, col):
    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    d.line([(s * 0.16, s * 0.48), (s * 0.5, s * 0.18), (s * 0.84, s * 0.48)], fill=col, width=lw, joint="curve")
    d.line([(s * 0.26, s * 0.4), (s * 0.26, s * 0.82), (s * 0.74, s * 0.82), (s * 0.74, s * 0.4)], fill=col, width=lw, joint="curve")
    d.rounded_rectangle((s * 0.43, s * 0.58, s * 0.57, s * 0.82), radius=s * 0.02, outline=col, width=lw)
    return finish(im, size)


def ic_case(size, col):
    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    d.rounded_rectangle((s * 0.14, s * 0.32, s * 0.86, s * 0.8), radius=s * 0.07, outline=col, width=lw)
    d.rounded_rectangle((s * 0.37, s * 0.18, s * 0.63, s * 0.34), radius=s * 0.04, outline=col, width=lw)
    d.line((s * 0.14, s * 0.52, s * 0.86, s * 0.52), fill=col, width=lw)
    return finish(im, size)


def ic_gift(size, col):
    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    d.rounded_rectangle((s * 0.18, s * 0.4, s * 0.82, s * 0.56), radius=s * 0.03, outline=col, width=lw)
    d.rounded_rectangle((s * 0.24, s * 0.56, s * 0.76, s * 0.84), radius=s * 0.03, outline=col, width=lw)
    d.line((s * 0.5, s * 0.4, s * 0.5, s * 0.84), fill=col, width=lw)
    d.ellipse((s * 0.28, s * 0.18, s * 0.5, s * 0.4), outline=col, width=lw)
    d.ellipse((s * 0.5, s * 0.18, s * 0.72, s * 0.4), outline=col, width=lw)
    return finish(im, size)


def ic_star(size, col):
    import math

    im = icon_canvas(size)
    d, s, lw = ImageDraw.Draw(im), size * SS, int(size * SS * 0.06)
    pts = []
    for i in range(10):
        r = s * (0.36 if i % 2 == 0 else 0.15)
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((s / 2 + r * math.cos(a), s * 0.53 + r * math.sin(a)))
    d.line(pts + [pts[0], pts[1]], fill=col, width=lw, joint="curve")
    return finish(im, size)


def ic_question(size, col):
    im = icon_canvas(size)
    s = size * SS
    f = text_mask("?", SANS_B, int(s * 0.62))
    lay = Image.new("RGBA", f.size, col)
    lay.putalpha(f)
    im.alpha_composite(lay, (int(s / 2 - f.width / 2), int(s / 2 - f.height / 2)))
    return finish(im, size)


HIGHLIGHTS = [("2027", ic_calendar), ("family", ic_home), ("couples", ic_heart), ("corporate", ic_case),
              ("gifts", ic_gift), ("reviews", ic_star), ("how-it-works", ic_question)]


def highlight(fn, dark):
    bg, col = (NAVY, CREAM) if dark else (PAPER, NAVY)
    cv = Image.new("RGBA", (1080, 1920), bg + (255,))
    ring = Image.new("RGBA", (720 * SS, 720 * SS), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((6 * SS, 6 * SS, 714 * SS, 714 * SS), outline=GOLD + (255,), width=6 * SS)
    put(cv, ring.resize((720, 720), Image.LANCZOS), 540, 960)
    put(cv, fn(400, col + (255,)), 540, 960)
    return cv


# ---------------------------------------------------------------- the kit
COVERS = {
    # name: (width, height, always-visible box, kwargs)
    "facebook-cover-1640x624": (1640, 624, (270, 80, 1370, 560), {}),  # phones show the middle ~1110 px; avatar sits bottom-left
    "youtube-banner-2560x1440": (2560, 1440, (507, 509, 2053, 931), {}),  # 1546x423 shows on every device
    "x-header-1500x500": (1500, 500, (300, 50, 1450, 430), {}),  # avatar covers the bottom-left corner
    "linkedin-banner-1584x396": (1584, 396, (470, 40, 1540, 356), {}),  # personal page: avatar on the left
    "linkedin-company-1128x191": (1128, 191, (40, 18, 1100, 173), {"headline": ("A year worth keeping.",), "text_share": 0.5}),
    "whatsapp-business-cover-1920x1080": (1920, 1080, (160, 220, 1760, 860), {}),
}


def save(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, quality=95) if path.suffix == ".jpg" else img.convert("RGB").save(path, optimize=True)


def main():
    for reverse, tag in ((False, "light"), (True, "dark")):
        big = profile(1080, reverse)
        save(big, OUT / "profile" / f"everfold-profile-{tag}-1080.png")
        for s in (800, 400):
            save(big.resize((s, s), Image.LANCZOS), OUT / "profile" / f"everfold-profile-{tag}-{s}.png")
    for name, (w, h, safe, kw) in COVERS.items():
        for dark in (False, True):
            img = cover(w, h, safe, dark=dark, fold_size=int(min(h * 0.14, 120)), **kw)
            save(img, OUT / "covers" / f"{name}-{'dark' if dark else 'light'}.png")
    for label, fn in HIGHLIGHTS:
        for dark in (False, True):
            save(highlight(fn, dark), OUT / "instagram-highlights" / f"highlight-{label}-{'dark' if dark else 'light'}.png")
    print("written to", OUT)


if __name__ == "__main__":
    main()
