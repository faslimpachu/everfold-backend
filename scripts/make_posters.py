"""EVERFOLD feed posters for Instagram and Facebook (1080x1350, 4:5).

Eight editorial posters for the 2027 Collection, alternating paper and navy so they also read as a
grid on the profile. Brand palette and marks from the social kit; products are the real collection
renders as desk calendars. Captions to post with them are in docs/brand/posters/README.md.

    PYTHONPATH=<dir with PyMuPDF> python scripts/make_posters.py      -> docs/brand/posters/
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from make_ad_video import ROOT, SANS, SANS_B, SERIF, mock, page_src, put, text, text_mask, font
from make_social_assets import CREAM, GOLD, GOLD_DEEP, MUTED, NAVY, PAPER, svg
from make_story_reel import home_backdrop

OUT = ROOT / "docs" / "brand" / "posters"
W, H, M = 1080, 1350, 84
MUTED_DARK = (178, 188, 196)


# ---------------------------------------------------------------- canvas, grain, light
@lru_cache(None)
def grain():
    rng = np.random.default_rng(4)
    n = rng.normal(128, 50, (H, W)).clip(0, 255).astype(np.uint8)
    g = Image.fromarray(n)
    return Image.merge("RGBA", (g, g, g, Image.new("L", (W, H), 9)))


@lru_cache(None)
def light(dark, cx, cy, r):
    ys, xs = np.mgrid[0:H, 0:W]
    d = np.clip(1 - np.hypot(xs - cx, ys - cy) / r, 0, 1) ** 1.6
    a = (d * (60 if dark else 150)).astype(np.uint8)
    lay = Image.new("RGBA", (W, H), (255, 255, 255, 255) if not dark else (70, 98, 120, 255))
    lay.putalpha(Image.fromarray(a))
    return lay


def base(dark=False, spot=(540, 900, 720)):
    cv = Image.new("RGBA", (W, H), (NAVY if dark else PAPER) + (255,))
    cv.alpha_composite(light(dark, *spot))
    return cv


def finish(cv):
    cv.alpha_composite(grain())
    return cv.convert("RGB")


# ---------------------------------------------------------------- typography
def wrap(s, fname, size, maxw):
    f = font(fname, size)
    lines, cur = [], ""
    for wd in s.split():
        trial = (cur + " " + wd).strip()
        if cur and f.getlength(trial) > maxw:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    return lines + [cur]


def header(cv, dark, n, label="THE 2027 COLLECTION"):
    put(cv, svg("everfold-wordmark-reverse.svg" if dark else "everfold-wordmark.svg", 168), M, 92, anchor="lm")
    text(cv, label, SANS_B, 17, GOLD if dark else GOLD_DEEP, W - M, 92, anchor="rm", tracking=4.5)


def footer(cv, dark, n, left="Personalised desk calendars, designed by you"):
    ImageDraw.Draw(cv).line((M, H - 96, W - M, H - 96), fill=(GOLD if dark else GOLD_DEEP) + (255,), width=1)
    text(cv, left, SANS, 19, MUTED_DARK if dark else MUTED, M, H - 60, anchor="lm")
    text(cv, f"No. {n:02d}", SANS_B, 19, GOLD if dark else GOLD_DEEP, W - M, H - 60, anchor="rm", tracking=2)


def headline(cv, dark, y, kicker, head, sub=None, size=96, maxw=W - 2 * M, align="l"):
    ink, sub_c, k_c = (CREAM, MUTED_DARK, GOLD) if dark else (NAVY, MUTED, GOLD_DEEP)
    x, anchor = (M, "lm") if align == "l" else (W / 2, "mm")
    if kicker:
        text(cv, kicker, SANS_B, 19, k_c, x, y, anchor=anchor, tracking=5)
        y += 58
    lh = size * 1.04
    for line in (head if isinstance(head, list) else wrap(head, SERIF, size, maxw)):
        text(cv, line, SERIF, size, ink, x, y + lh / 2, anchor=anchor)
        y += lh
    if sub:
        y += 18
        for line in wrap(sub, SANS, 29, maxw):
            text(cv, line, SANS, 29, sub_c, x, y + 20, anchor=anchor)
            y += 42
    return y


def stand(cv, slug, page, h, x, shelf, angle=0.0):
    """A desk calendar whose page bottom rests on y=shelf."""
    m = mock(slug, page, int(h))
    pad, top = int(h * 0.10), int(h * 0.05)
    put(cv, m, x, shelf - (pad + top + int(h)) + m.height / 2, angle=angle)


def shelf_band(cv, y, dark):
    c = NAVY if dark else PAPER
    ImageDraw.Draw(cv).rectangle((0, y, W, H), fill=tuple(int(v * (0.9 if dark else 0.955)) for v in c) + (255,))


# ---------------------------------------------------------------- the posters
def p_launch():
    cv = base(False, (540, 980, 700))
    header(cv, False, 1)
    headline(cv, False, 196, "INTRODUCING", ["The 2027", "Collection."], "Ten new desk calendars, designed to be kept.", size=112)
    shelf = 1150
    shelf_band(cv, shelf, False)
    stand(cv, "twelve-months-of-us", "cover", 470, 300, shelf)
    stand(cv, "riviera", "cover", 470, 780, shelf)
    stand(cv, "golden-hours", "cover", 380, 540, shelf + 6)
    footer(cv, False, 1)
    return finish(cv)


COLLECTION = [("Golden Hours", "Family"), ("Little Chapters", "Family"), ("Twelve Months of Us", "Couples"),
              ("Film Journal", "Couples"), ("Meridian", "Corporate"), ("Monolith", "Corporate"),
              ("Riviera", "Lifestyle"), ("Herbarium", "Lifestyle"), ("Twenty Seven", "Typography"), ("Bauhaus Days", "Typography")]


def p_range():
    cv = base(True, (540, 300, 800))
    header(cv, True, 2)
    y = headline(cv, True, 196, "THE COLLECTION", ["Ten designs.", "One for every", "kind of year."], size=88)
    y = max(y + 40, 560)
    row = (H - 150 - y) / len(COLLECTION)
    d = ImageDraw.Draw(cv)
    for i, (name, cat) in enumerate(COLLECTION):
        cy = y + row * (i + 0.5)
        text(cv, f"{i + 1:02d}", SANS_B, 19, GOLD, M, cy, anchor="lm", tracking=2)
        text(cv, name, SERIF, 44, CREAM, M + 64, cy, anchor="lm")
        text(cv, cat.upper(), SANS_B, 16, MUTED_DARK, W - M, cy, anchor="rm", tracking=4)
        if i < len(COLLECTION) - 1:
            d.line((M, y + row * (i + 1), W - M, y + row * (i + 1)), fill=(56, 74, 88, 255), width=1)
    footer(cv, True, 2)
    return finish(cv)


def p_family():
    cv = base(False, (540, 900, 720))
    header(cv, False, 3)
    headline(cv, False, 196, "FAMILY  ·  GOLDEN HOURS", "Your family's year, on your desk.", "One big photograph and three little ones, every month.", size=96)
    shelf = 1150
    shelf_band(cv, shelf, False)
    stand(cv, "golden-hours", "month-05", 555, W / 2, shelf)
    footer(cv, False, 3)
    return finish(cv)


def p_couples():
    cv = base(True, (620, 860, 700))
    header(cv, True, 4)
    headline(cv, True, 196, "COUPLES  ·  TWELVE MONTHS OF US", ["Twelve months", "of us."], "Your favourite photos together, a new layout every month.", size=104)
    shelf = 1150
    shelf_band(cv, shelf, True)
    stand(cv, "twelve-months-of-us", "cover", 490, 360, shelf)
    stand(cv, "twelve-months-of-us", "month-02", 560, 690, shelf + 4)
    footer(cv, True, 4)
    return finish(cv)


def p_parents():
    room = home_backdrop("golden-hours", "month-05", 470, "fam-sofa")
    cv = room.crop((0, 590, W, 590 + H)).convert("RGBA")
    shelf_y = 1379 - 590
    ImageDraw.Draw(cv).rectangle((0, shelf_y + 40, W, H), fill=(228, 214, 194, 255))
    put(cv, svg("everfold-wordmark.svg", 168), M, 92, anchor="lm")
    text(cv, "A GIFT FOR PARENTS", SANS_B, 17, NAVY, W - M, 92, anchor="rm", tracking=4.5)
    y = shelf_y + 92
    for line, col in (("They can't scroll.", NAVY), ("But they can turn a page.", GOLD_DEEP)):
        text(cv, line, SERIF, 78, col, M, y + 40, anchor="lm")
        y += 82
    text(cv, "Send them the year: your photos and their dates, on their table.", SANS, 26, (90, 84, 74), M, y + 34, anchor="lm")
    ImageDraw.Draw(cv).line((M, H - 96, W - M, H - 96), fill=GOLD_DEEP + (255,), width=1)
    text(cv, "Personalised desk calendars, designed by you", SANS, 19, (110, 100, 88), M, H - 60, anchor="lm")
    text(cv, "No. 05", SANS_B, 19, GOLD_DEEP, W - M, H - 60, anchor="rm", tracking=2)
    return finish(cv)


def p_corporate():
    cv = base(False, (540, 900, 720))
    header(cv, False, 6)
    headline(cv, False, 196, "CORPORATE GIFTING", "Your brand, on every desk. All year.", "Add your logo, colours and company dates to Meridian or Monolith.", size=92)
    shelf = 1150
    shelf_band(cv, shelf, False)
    stand(cv, "monolith", "cover", 560, 760, shelf)
    stand(cv, "meridian", "cover", 420, 400, shelf + 6)
    footer(cv, False, 6)
    return finish(cv)


FEATURES = [("Your dates, built in", "Birthdays and anniversaries marked in each design's own style."),
            ("Holidays included", "Indian public holidays as standard; Kerala holidays optional."),
            ("Edit from your phone", "Change photos, words, colours and dates."),
            ("A5 desk format", "Portrait or landscape: a cover and twelve months.")]


def p_details():
    cv = base(True, (820, 900, 600))
    header(cv, True, 7)
    y = headline(cv, True, 196, "THE DETAILS", ["Every detail,", "considered."], size=100)
    y += 50
    col_w = 560
    for i, (t, dsc) in enumerate(FEATURES):
        text(cv, f"{i + 1:02d}", SERIF, 50, GOLD, M, y + 26, anchor="lm")
        text(cv, t, SANS_B, 30, CREAM, M + 90, y + 14, anchor="lm")
        yy = y + 52
        for line in wrap(dsc, SANS, 24, col_w - 90):
            text(cv, line, SANS, 24, MUTED_DARK, M + 90, yy, anchor="lm")
            yy += 34
        y = yy + 34
    shelf = 1150
    stand(cv, "twenty-seven", "month-05", 400, 850, shelf)
    footer(cv, True, 7)
    return finish(cv)


def p_typography():
    cv = base(False, (540, 900, 720))
    header(cv, False, 8)
    headline(cv, False, 196, "TYPOGRAPHY COLLECTION", "Beautiful, even without a single photo.", "Twenty Seven and Bauhaus Days: pure type, colour and shape.", size=92)
    shelf = 1150
    shelf_band(cv, shelf, False)
    stand(cv, "twenty-seven", "cover", 560, 330, shelf)
    stand(cv, "bauhaus-days", "month-03", 430, 700, shelf + 6)
    footer(cv, False, 8)
    return finish(cv)


POSTERS = [("01-launch", p_launch), ("02-the-collection", p_range), ("03-family", p_family), ("04-couples", p_couples),
           ("05-gift-for-parents", p_parents), ("06-corporate", p_corporate), ("07-the-details", p_details), ("08-typography", p_typography)]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in POSTERS:
        fn().save(OUT / f"everfold-poster-{name}.jpg", quality=94, subsampling=0)
    print("written to", OUT)


if __name__ == "__main__":
    main()
