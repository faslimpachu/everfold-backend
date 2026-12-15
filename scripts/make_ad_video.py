"""EVERFOLD 2027 Collection: 30-second vertical ad (1080x1920, 30 fps, H.264 + AAC).

Built from the real collection renders in docs/collections/pilot/ and the brand wordmark; the music
bed is synthesised here (original, no licensing). Every scene change lands on a beat (100 bpm).

    PYTHONPATH=<dir with imageio_ffmpeg + PyMuPDF> python scripts/make_ad_video.py
    ... --stills 2,5,9,19,24,29     # write PNG frames for review instead of the video

Storyboard (beats of 0.6 s):
    0.0  Intro       "New for 2027 is almost here."
    3.6  Tagline     "Ten new desk calendars, designed to be kept."
    6.0  Carousel    the ten collections, two beats each, page colour drives the background
   18.0  Your year   "Your photos. Your dates. Your year." over twelve months dropping onto a stack
   22.8  Details     moving wall of month pages + feature list
   26.4  End card    fanned covers, "The 2027 Collection", Create your calendar
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "docs" / "collections" / "pilot"
FONTS = ROOT / "assets" / "fonts"
BRAND = ROOT / "apps" / "web" / "public" / "brand"
SEED = ROOT / "apps" / "api" / "apps" / "design_templates" / "seed" / "collections" / "pilot.json"
OUT = ROOT / "docs" / "collections" / "ad"

W, H, FPS, DUR, BEAT = 1080, 1920, 30, 30.0, 0.6
INK, EMBER, WHITE = (12, 12, 12), (252, 59, 0), (255, 255, 255)
WARM, PAPER = (244, 241, 236), (238, 233, 225)
SERIF, SANS, SANS_B = "InstrumentSerif-Regular.ttf", "Inter-Regular.ttf", "Inter-Bold.ttf"


# ---------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def eo(x):  # ease out cubic
    x = clamp(x)
    return 1 - (1 - x) ** 3


def eio(x):  # ease in-out cubic
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(c1, c2, t):
    return tuple(round(lerp(a, b, t)) for a, b in zip(c1, c2))


def lum(c):
    return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255


@lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


@lru_cache(None)
def text_mask(text, fname, size, tracking=0):
    f = font(fname, size)
    asc, desc = f.getmetrics()
    width = sum(f.getlength(c) for c in text) + tracking * (len(text) - 1) if tracking else f.getlength(text)
    m = Image.new("L", (int(width) + 16, asc + desc + 16), 0)
    d = ImageDraw.Draw(m)
    if tracking:
        x = 8
        for c in text:
            d.text((x, 8), c, font=f, fill=255)
            x += f.getlength(c) + tracking
    else:
        d.text((8, 8), text, font=f, fill=255)
    bb = m.getbbox()
    return m.crop((bb[0], 0, bb[2], m.height)) if bb else m


def fit(text, fname, size, maxw, tracking=0):
    while size > 12 and text_mask(text, fname, size, tracking).width > maxw:
        size -= 2
    return size


def with_alpha(img, alpha):
    if alpha >= 1:
        return img
    a = np.asarray(img.getchannel("A"), dtype=np.float32) * alpha
    img = img.copy()
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img


def composite(canvas, img, x, y):
    x, y = round(x), round(y)
    sx, sy = max(0, -x), max(0, -y)
    x0, y0 = max(0, x), max(0, y)
    w, h = min(img.width - sx, canvas.width - x0), min(img.height - sy, canvas.height - y0)
    if w <= 0 or h <= 0:
        return
    if sx or sy or w < img.width or h < img.height:
        img = img.crop((sx, sy, sx + w, sy + h))
    canvas.alpha_composite(img, (x0, y0))


def put(canvas, img, x, y, anchor="mm", alpha=1.0, scale=1.0, angle=0.0):
    if alpha <= 0.003:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.BICUBIC)
    if abs(angle) > 0.01:
        img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
    img = with_alpha(img, alpha)
    ax = {"l": 0, "m": img.width / 2, "r": img.width}[anchor[0]]
    ay = {"t": 0, "m": img.height / 2, "b": img.height}[anchor[1]]
    composite(canvas, img, x - ax, y - ay)


def text(canvas, s, fname, size, color, x, y, anchor="mm", alpha=1.0, tracking=0, scale=1.0):
    m = text_mask(s, fname, size, tracking)
    layer = Image.new("RGBA", m.size, tuple(color) + (255,))
    layer.putalpha(m)
    put(canvas, layer, x, y, anchor, alpha, scale)


def canvas(color):
    return Image.new("RGBA", (W, H), tuple(color) + (255,))


@lru_cache(None)
def svg_png(name, width):
    import fitz  # PyMuPDF

    doc = fitz.open(str(BRAND / name))
    page = doc[0]
    z = width / page.rect.width
    pix = page.get_pixmap(matrix=fitz.Matrix(z, z), alpha=True)
    return Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)


def wordmark(cv, x, y, width, darkness, alpha=1.0):
    """darkness 1 -> ink wordmark (light grounds), 0 -> reversed (dark grounds)."""
    put(cv, svg_png("everfold-wordmark.svg", width), x, y, alpha=alpha * darkness)
    put(cv, svg_png("everfold-wordmark-reverse.svg", width), x, y, alpha=alpha * (1 - darkness))


# ---------------------------------------------------------------- calendar mock-ups
@lru_cache(None)
def page_src(slug, page):
    return Image.open(PILOT / slug / f"{page}.png").convert("RGB")


@lru_cache(maxsize=256)
def mock(slug, page, h):
    """A desk-calendar page: the real render, wire-o binding across the top and a soft contact shadow."""
    src = page_src(slug, page)
    w = round(src.width * h / src.height)
    pg = src.resize((w, h), Image.LANCZOS)
    pad, top = int(h * 0.10), int(h * 0.05)
    size = (w + 2 * pad, h + 2 * pad + top)
    sh = Image.new("L", size, 0)
    ImageDraw.Draw(sh).rectangle((pad + h * 0.01, pad + top + h * 0.03, pad + w - h * 0.01, pad + top + h + h * 0.025), fill=125)
    sh = sh.filter(ImageFilter.GaussianBlur(max(2, h * 0.03)))
    out = Image.new("RGBA", size, (25, 18, 10, 255))
    out.putalpha(sh)
    out.paste(pg, (pad, pad + top))
    return Image.alpha_composite(out, rings_layer(w, h))


@lru_cache(maxsize=64)
def rings_layer(w, h):
    """Wire-o binding for a page of w x h, in mock() coordinates (same canvas size as the mock)."""
    pad, top = int(h * 0.10), int(h * 0.05)
    lay = Image.new("RGBA", (w + 2 * pad, h + 2 * pad + top), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    edge, sp, lw, st = pad + top, max(8, h * 0.026), max(3, h * 0.010), max(1, round(h * 0.0035))
    count = int((w - 3 * sp) / sp)
    x0 = pad + (w - (count - 1) * sp) / 2
    for i in range(count):
        x = x0 + i * sp
        r = lw * 0.42
        d.ellipse((x - r, edge + h * 0.013 - r, x + r, edge + h * 0.013 + r), fill=(28, 28, 30, 210))
        d.rounded_rectangle((x - lw / 2, edge - h * 0.028, x + lw / 2, edge + h * 0.015), radius=lw / 2, outline=(62, 62, 66, 255), width=st)
    return lay


def fit_mock(slug, page, box_w, box_h):
    src = page_src(slug, page)
    return mock(slug, page, int(min(box_h, box_w * src.height / src.width)))


def border_colour(slug):
    a = np.asarray(page_src(slug, "cover"))
    ring = np.concatenate([a[:10].reshape(-1, 3), a[-10:].reshape(-1, 3), a[:, :10].reshape(-1, 3), a[:, -10:].reshape(-1, 3)])
    return tuple(int(v) for v in np.median(ring, axis=0))


# ---------------------------------------------------------------- scenes (t = seconds since the scene start)
ORDER = ["golden-hours", "twelve-months-of-us", "film-journal", "riviera", "herbarium",
         "little-chapters", "meridian", "twenty-seven", "bauhaus-days", "monolith"]
META = {c["slug"]: c for c in json.loads(SEED.read_text(encoding="utf-8"))["collections"]}
SLOT = 2 * BEAT


def ground(slug):
    c = border_colour(slug)
    return lerpc(c, INK, 0.08) if lum(c) > 0.45 else lerpc(c, WHITE, 0.09)


GROUNDS = {}


def scene_intro(t):
    cv = canvas(INK)
    out = 1 - eio((t - 3.0) / 0.55)
    text(cv, "NEW FOR", SANS_B, 30, EMBER, W / 2, 660, alpha=eo((t - 0.15) / 0.6) * out, tracking=12)
    a = eo((t - 0.35) / 0.9)
    text(cv, "2027", SERIF, 400, WHITE, W / 2, 905 + 70 * (1 - a), alpha=a * out, scale=1 + 0.03 * t / 3.6)
    r = eo((t - 0.95) / 0.6)
    if r > 0 and out > 0:
        bar = Image.new("RGBA", (max(1, int(150 * r)), 4), EMBER + (255,))
        put(cv, bar, W / 2, 1115, alpha=out)
    b = eo((t - 1.3) / 0.7)
    text(cv, "is almost here.", SERIF, 96, (225, 225, 225), W / 2, 1220 + 30 * (1 - b), alpha=b * out)
    return cv


def scene_tagline(t):
    cv = canvas(INK)
    a, b, c = eo(t / 0.6), eo((t - 0.45) / 0.6), eo((t - 1.0) / 0.6)
    s = fit("Ten new desk calendars,", SERIF, 100, 960)
    text(cv, "Ten new desk calendars,", SERIF, s, WHITE, W / 2, 860 + 34 * (1 - a), alpha=a)
    text(cv, "designed to be kept.", SERIF, s, EMBER, W / 2, 985 + 34 * (1 - b), alpha=b)
    line = "Family  ·  Couples  ·  Corporate  ·  Lifestyle  ·  Typography"
    text(cv, line, SANS, fit(line, SANS, 30, 960), (150, 150, 150), W / 2, 1140, alpha=c)
    return cv


def _carousel_card(cv, slug, x, scale, alpha):
    put(cv, fit_mock(slug, "cover", 960, 880), x, 860, alpha=alpha, scale=scale)


def _carousel_labels(cv, slug, tc, muted, alpha, dy):
    m = META[slug]
    text(cv, m["categoryName"].upper(), SANS_B, 26, EMBER, W / 2, 1430 + dy, alpha=alpha, tracking=7)
    text(cv, m["name"], SERIF, fit(m["name"], SERIF, 108, 960), tc, W / 2, 1515 + dy, alpha=alpha)
    text(cv, m["tagline"], SANS, fit(m["tagline"], SANS, 34, 940), muted, W / 2, 1610 + dy, alpha=alpha)


def scene_carousel(t):
    t = max(0.0, t)
    i = min(int(t // SLOT), len(ORDER) - 1)
    u = t - i * SLOT
    p = eio(u / 0.5) if i > 0 else 1.0
    cur = ORDER[i]
    prev = ORDER[i - 1] if i > 0 else None
    bg = lerpc(GROUNDS[prev], GROUNDS[cur], p) if prev else GROUNDS[cur]
    dark = clamp((lum(bg) - 0.38) / 0.2)
    tc = lerpc(WHITE, INK, dark)
    muted = lerpc(tc, bg, 0.4)
    cv = canvas(bg)
    wordmark(cv, W / 2, 205, 230, dark)
    if prev and p < 1:
        _carousel_card(cv, prev, W / 2 - p * W * 0.9, 1.035 * (1 - 0.12 * p), 1 - 0.5 * p)
        _carousel_labels(cv, prev, tc, muted, 1 - eo(u / 0.22), -20 * eo(u / 0.22))
    kb = 1 + 0.035 * clamp(u / SLOT)
    _carousel_card(cv, cur, W / 2 + (1 - p) * W * 0.9, kb * (0.94 + 0.06 * p), 1.0)
    q = eo((u - 0.18) / 0.45)
    _carousel_labels(cv, cur, tc, muted, q, 36 * (1 - q))
    shown = i + 1 if p >= 0.5 else i
    text(cv, f"{shown:02d}  /  {len(ORDER)}", SANS, 26, muted, W / 2, 1720, tracking=3)
    return cv


_rng = random.Random(7)
STACK = [(f"month-{m:02d}", _rng.uniform(-3.2, 3.2), _rng.uniform(-14, 14), _rng.uniform(-10, 10)) for m in range(1, 13)]


@lru_cache(None)
def settled(k):
    page, ang, _, _ = STACK[k]
    return mock("twelve-months-of-us", page, 860).rotate(ang, resample=Image.BICUBIC, expand=True)


def scene_stack(t):
    cv = canvas(WARM)
    for j, (s, col) in enumerate([("Your photos.", INK), ("Your dates.", INK), ("Your year.", EMBER)]):
        a = eo((t - 0.1 - j * 2 * BEAT) / 0.55)
        text(cv, s, SERIF, 112, col, W / 2, 310 + j * 118 + 30 * (1 - a), alpha=a)
    cx, cy = W / 2, 1235
    for k, (page, ang, dx, dy) in enumerate(STACK):
        tk = 0.25 + 0.3 * k
        p = eo((t - tk) / 0.42)
        if p <= 0:
            break
        if p >= 1:
            put(cv, settled(k), cx + dx, cy + dy)
        else:
            spin = (1 - p) * 12 * (1 if k % 2 else -1)
            put(cv, mock("twelve-months-of-us", page, 860), cx + dx, cy + dy + (1 - p) * 1150, alpha=clamp(p * 3), angle=ang + spin)
    return cv


ROW1 = [("golden-hours", "month-05"), ("film-journal", "month-03"), ("herbarium", "month-04"), ("meridian", "month-02"), ("bauhaus-days", "month-06")]
ROW2 = [("riviera", "month-07"), ("little-chapters", "month-03"), ("twenty-seven", "month-05"), ("monolith", "month-09"), ("twelve-months-of-us", "month-08")]
FEATURES = [
    "Birthdays & anniversaries, marked in style",
    "Indian holidays built in, Kerala optional",
    "A5 desk format, portrait or landscape",
    "Edit every page from your phone",
]


def _row(cv, items, h, y, start):
    x = start
    for slug, page in items:
        src = page_src(slug, page)
        w = h * src.width / src.height
        put(cv, mock(slug, page, h), x + w / 2, y)
        x += w + 38


def scene_features(t):
    cv = canvas(PAPER)
    _row(cv, ROW1, 300, 430, -230 - 55 * t)
    _row(cv, ROW2, 420, 860, -560 + 55 * t)
    a = eo((t - 0.05) / 0.5)
    text(cv, "Every detail, considered.", SERIF, 86, INK, W / 2, 1165 + 24 * (1 - a), alpha=a)
    size = min(fit(f, SANS, 38, 820) for f in FEATURES)
    for i, f in enumerate(FEATURES):
        b = eo((t - 0.35 - 0.3 * i) / 0.5)
        y = 1285 + 92 * i
        dot = Image.new("RGBA", (18, 18), (0, 0, 0, 0))
        ImageDraw.Draw(dot).ellipse((0, 0, 17, 17), fill=EMBER + (255,))
        put(cv, dot, 150 + 24 * (1 - b), y, alpha=b)
        text(cv, f, SANS, size, INK, 185 + 24 * (1 - b), y, anchor="lm", alpha=b)
    return cv


FAN = [("twelve-months-of-us", 318, 800, 9.0), ("twenty-seven", 762, 800, -9.0), ("riviera", 540, 745, 0.0)]


def scene_end(t):
    cv = canvas(INK)
    for j, (slug, x, y, ang) in enumerate(FAN):
        p = eo((t - 0.1 - 0.12 * j) / 0.75)
        put(cv, mock(slug, "cover", 600), x, y + 260 * (1 - p), alpha=clamp(p * 2), angle=ang * p)
    a, b, c, d = (eo((t - s) / 0.5) for s in (0.5, 0.75, 1.0, 1.25))
    text(cv, "The 2027 Collection", SERIF, 104, WHITE, W / 2, 1265 + 26 * (1 - a), alpha=a)
    sub = "Personalised desk calendars. Design yours in minutes."
    text(cv, sub, SANS, fit(sub, SANS, 34, 930), (170, 170, 170), W / 2, 1360 + 20 * (1 - b), alpha=b)
    btn = Image.new("RGBA", (580, 118), (0, 0, 0, 0))
    ImageDraw.Draw(btn).rounded_rectangle((0, 0, 579, 117), radius=59, fill=EMBER + (255,))
    m = text_mask("Create your calendar  →", SANS_B, 38)
    label = Image.new("RGBA", m.size, INK + (255,))
    label.putalpha(m)
    btn.alpha_composite(label, ((btn.width - m.width) // 2, (btn.height - m.height) // 2))
    put(cv, btn, W / 2, 1500, alpha=c, scale=0.92 + 0.08 * c)
    wordmark(cv, W / 2, 245, 300, 0.0, alpha=d)
    return cv


SCENES = [(0.0, scene_intro), (3.6, scene_tagline), (6.0, scene_carousel), (18.0, scene_stack), (22.8, scene_features), (26.4, scene_end)]
TRANSITIONS = {6.0: ("wipe", 0.6), 18.0: ("fade", 0.5), 22.8: ("fade", 0.5), 26.4: ("wipe", 0.6)}


def scene_index(gt):
    i = 0
    for k, (s, _) in enumerate(SCENES):
        if gt >= s:
            i = k
    return i


def frame(gt):
    for b, (kind, d) in TRANSITIONS.items():
        if b - d / 2 <= gt < b + d / 2:
            k = [s for s, _ in SCENES].index(b)
            (sa, fa), (sb, fb) = SCENES[k - 1], SCENES[k]
            A, B = fa(gt - sa), fb(gt - sb)
            p = eio((gt - (b - d / 2)) / d)
            if kind == "fade":
                return Image.blend(A, B, p)
            yb = round(H * (1 - p))
            A.paste(B.crop((0, yb, W, H)), (0, yb))
            if 0 < yb < H:
                ImageDraw.Draw(A).rectangle((0, max(0, yb - 7), W, yb), fill=EMBER + (255,))
            return A
    s, f = SCENES[scene_index(gt)]
    return f(gt - s)


# ---------------------------------------------------------------- music (original, synthesised)
SR = 44100


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def music(path):
    n = int(SR * DUR)
    pad, arp, drums = np.zeros(n), np.zeros(n), np.zeros(n)
    rng = np.random.default_rng(3)
    C, Am, F, G = [48, 55, 64, 71, 74], [45, 52, 60, 67, 72], [41, 48, 57, 64, 69], [43, 50, 59, 62, 67]
    bars = [C, Am, F, G, C, Am, F, G, C, Am, G, C, C]  # bar 10 -> G, resolves to C on the end card (beat 44)
    bar = 4 * BEAT

    def add(buf, start, sig):
        i0 = int(start * SR)
        if i0 >= n:
            return
        sig = sig[: n - i0]
        buf[i0 : i0 + len(sig)] += sig

    for b, ch in enumerate(bars):
        s = b * bar
        if s >= DUR or b > 11:
            break
        last = b == 11
        length = (DUR - s) if last else bar + 0.9
        tt = np.arange(int(length * SR)) / SR
        env = np.minimum(1, tt / 0.35) * np.minimum(1, (length - tt) / (2.2 if last else 0.9))
        for m in ch:
            f = midi(m + 12)
            for det, gain in ((-0.0025, 0.5), (0.0, 1.0), (0.0025, 0.5)):
                ph = rng.uniform(0, 2 * np.pi)
                add(pad, s, 0.018 * gain * env * (np.sin(2 * np.pi * f * (1 + det) * tt + ph) + 0.18 * np.sin(4 * np.pi * f * tt + ph)))
        # bass
        tb = np.arange(int(bar * SR)) / SR
        fb = midi(ch[0] - 12 if ch[0] > 44 else ch[0])
        add(pad, s, 0.16 * np.exp(-tb / 0.9) * np.minimum(1, tb / 0.01) * (np.sin(2 * np.pi * fb * tb) + 0.25 * np.sin(4 * np.pi * fb * tb)))
        # arpeggio: quarters in the intro, eighths once the collection starts, silent on the end card
        pattern = [0, 2, 4, 3, 1, 3, 2, 4]
        for e in range(8):
            when = s + e * BEAT / 2
            if when >= 26.4 or (when < 6.0 and e % 2):
                continue
            f = midi(ch[pattern[e]] + 24)
            tp = np.arange(int(0.9 * SR)) / SR
            env_p = np.exp(-tp / 0.26) * np.minimum(1, tp / 0.004)
            add(arp, when, 0.075 * env_p * (np.sin(2 * np.pi * f * tp) + 0.3 * np.sin(4 * np.pi * f * tp) * np.exp(-tp / 0.08) + 0.08 * np.sin(6 * np.pi * f * tp)))
    # end-card chime
    for m in (72, 76, 79, 83):
        tp = np.arange(int(3.4 * SR)) / SR
        add(arp, 26.4 + (m - 72) * 0.012, 0.06 * np.exp(-tp / 1.1) * np.sin(2 * np.pi * midi(m) * tp))
    # echo on the arpeggio bus
    d = int(0.45 * SR)
    wet = arp.copy()
    for k in range(1, 5):
        wet[k * d :] += arp[: n - k * d] * (0.3 ** k)
    # soft kick on 1 and 3 and a whisper of hats, beats 10..44
    for beat in range(10, 44):
        s = beat * BEAT
        if beat % 2 == 0:
            tk = np.arange(int(0.4 * SR)) / SR
            freq = 46 + 80 * np.exp(-tk / 0.035)
            add(drums, s, 0.42 * np.exp(-tk / 0.18) * np.sin(2 * np.pi * np.cumsum(freq) / SR))
        if beat < 38:
            th = np.arange(int(0.08 * SR)) / SR
            noise = np.diff(rng.standard_normal(len(th) + 1))
            add(drums, s + BEAT / 2, 0.03 * np.exp(-th / 0.025) * noise)
    # riser into the end card
    tr = np.arange(int(1.2 * SR)) / SR
    noise = np.convolve(rng.standard_normal(len(tr)), np.ones(6) / 6, mode="same")
    add(drums, 25.2, 0.05 * (tr / 1.2) ** 2 * noise)
    mix = pad + wet + drums
    mix *= np.minimum(1, np.arange(n) / (0.02 * SR))
    mix = np.tanh(mix * 1.1)
    mix *= 0.89 / np.max(np.abs(mix))
    pcm = (mix * 32767).astype(np.int16)
    right = np.concatenate([np.zeros(int(0.011 * SR), dtype=np.int16), pcm])[:n]  # a little width
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, right]).tobytes())


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", default="")
    ap.add_argument("--out", default=str(OUT / "everfold-2027-collection-9x16.mp4"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    GROUNDS.update({s: ground(s) for s in ORDER})
    if args.stills:
        (OUT / "stills").mkdir(exist_ok=True)
        for s in args.stills.split(","):
            frame(float(s)).convert("RGB").save(OUT / "stills" / f"t{float(s):05.2f}.png")
        print("stills written to", OUT / "stills")
        return
    import imageio_ffmpeg

    wav = OUT / "music.wav"
    music(wav)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(frame(i / FPS).convert("RGB").tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    frame(29.9).convert("RGB").save(OUT / "poster.jpg", quality=92)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
