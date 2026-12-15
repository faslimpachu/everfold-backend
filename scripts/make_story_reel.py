"""EVERFOLD storytelling reel: "His first year" (1080x1920, 31.2 s, 30 fps, H.264 + AAC).

A parent's story told in reel-style captions: thousands of photos lost in the phone, three memories,
a quiet question on black, then the Little Chapters calendar flipping through his first year, the
calendar at home, and the call to action. Original 3/4 piano score (75 bpm, every cut on a bar line).

    PYTHONPATH=<dir with imageio_ffmpeg + PyMuPDF> python scripts/make_story_reel.py
    ... --stills 1.2,3.6,6,...   # PNG frames for review

Shares the drawing helpers and calendar mock-ups with make_ad_video.py.
"""
from __future__ import annotations

import argparse
import random
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from make_ad_video import (EMBER, INK, OUT, ROOT, SANS, SANS_B, SERIF, WARM, WHITE, H, W, clamp, eio, eo,
                           fit, font, ground, mock, page_src, put, rings_layer, text, text_mask, wordmark)

PHOTOS = ROOT / "assets" / "sample-photos"
FPS, DUR, BAR = 30, 31.2, 2.4  # 3/4 at 75 bpm: beat 0.8 s, bar 2.4 s
BEAT = BAR / 3


# ---------------------------------------------------------------- image helpers
@lru_cache(None)
def photo(key):
    return Image.open(PHOTOS / f"{key}.jpg").convert("RGB")


@lru_cache(None)
def cover_base(key, fx=0.5, fy=0.5, over=1.12, bw=False):
    """Photo cover-fitted to an oversize 9:16 frame for Ken Burns moves."""
    im = photo(key)
    tw, th = int(W * over), int(H * over)
    s = max(tw / im.width, th / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = clamp(fx * im.width - tw / 2, 0, im.width - tw)
    y = clamp(fy * im.height - th / 2, 0, im.height - th)
    im = im.crop((int(x), int(y), int(x) + tw, int(y) + th))
    if bw:
        im = ImageOps.grayscale(im).convert("RGB")
    return im


def ken_burns(key, u, fx=0.5, fy=0.5, z0=1.0, z1=1.08, dx=0.0, dy=0.0, bw=False):
    base = cover_base(key, fx, fy, bw=bw)
    z = z0 + (z1 - z0) * u
    cw, ch = base.width / (1.12 * z) * 1.0, base.height / (1.12 * z)
    cx = base.width / 2 + dx * u * base.width
    cy = base.height / 2 + dy * u * base.height
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return base.resize((W, H), Image.BILINEAR, box=box).convert("RGBA")


@lru_cache(None)
def bottom_shade(y0=900, strength=0.62):
    a = np.zeros((H, 1), dtype=np.float32)
    ys = np.arange(H)
    a[:, 0] = np.clip((ys - y0) / (H - y0), 0, 1) ** 1.4 * strength * 255
    m = Image.fromarray(np.repeat(a, W, axis=1).astype(np.uint8))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    lay.putalpha(m)
    return lay


@lru_cache(None)
def top_shade(y1=700, strength=0.5):
    a = np.clip(1 - np.arange(H) / y1, 0, 1) ** 1.3 * strength * 255
    m = Image.fromarray(np.repeat(a.reshape(H, 1), W, axis=1).astype(np.uint8))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    lay.putalpha(m)
    return lay


@lru_cache(None)
def grain(i):
    rng = np.random.default_rng(i)
    n = rng.normal(128, 40, (H // 2, W // 2)).clip(0, 255).astype(np.uint8)
    g = Image.fromarray(n).resize((W, H), Image.BILINEAR)
    lay = Image.merge("RGBA", (g, g, g, Image.new("L", (W, H), 14)))
    return lay


def add_grain(cv, t):
    cv.alpha_composite(grain(int(t * 12) % 4))


@lru_cache(None)
def shadow_mask(word, fname, size):
    m = text_mask(word, fname, size)
    pad = size // 3
    big = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0)
    big.paste(m, (pad, pad))
    return big.filter(ImageFilter.GaussianBlur(size / 9))


def caption(cv, s, t, y, size=64, fname=SANS_B, color=WHITE, hl=EMBER, maxw=900, stagger=0.085, alpha=1.0, shadow=0.7):
    """Reel caption: words pop in one by one; *word* is highlighted."""
    if alpha <= 0 or t < 0:
        return
    words, span = [], False  # (clean word, highlighted); *a few words* may span several words
    for wd in s.split():
        if wd.startswith("*"):
            span = True
        words.append((wd.replace("*", ""), span))
        if wd.rstrip(".,!?").endswith("*"):
            span = False
    lines, cur = [], []
    for wd in words:
        trial = " ".join(x for x, _ in cur + [wd])
        if cur and text_mask(trial, fname, size).width > maxw:
            lines.append(cur)
            cur = [wd]
        else:
            cur.append(wd)
    lines.append(cur)
    space = font(fname, size).getlength(" ") * 1.35  # masks are cropped to ink, so add back the side bearings
    lh = size * 1.2
    y0 = y - lh * (len(lines) - 1) / 2
    k = 0
    for li, line in enumerate(lines):
        clean = [c for c, _ in line]
        widths = [text_mask(c, fname, size).width for c in clean]
        x = W / 2 - (sum(widths) + space * (len(line) - 1)) / 2
        for (c, is_hl), wdt in zip(line, widths):
            a = eo((t - k * stagger) / 0.22)
            if a > 0:
                sc = 1 + 0.14 * (1 - a)
                cx, cy = x + wdt / 2, y0 + li * lh
                if shadow:
                    sm = shadow_mask(c, fname, size)
                    lay = Image.new("RGBA", sm.size, (0, 0, 0, 255))
                    lay.putalpha(sm)
                    put(cv, lay, cx, cy + size * 0.06, alpha=a * alpha * shadow, scale=sc)
                text(cv, c, fname, size, hl if is_hl else color, cx, cy, alpha=a * alpha, scale=sc)
            x += wdt + space
            k += 1


# ---------------------------------------------------------------- scene 1: the camera roll (0 - 4.8 s)
ROLL_KEYS = ["fam-baby", "baby-hand", "fam-water", "fam-bed", "fam-sofa", "baby-finger", "fam-beach", "fam-field",
             "fam-garden", "fam-four", "fam-kitchen", "fam-sunset", "kerala-houseboat", "kerala-boat", "cpl-beach", "kerala-tea"]
TILE, GAP, COLS, ROWS = 267, 4, 4, 26


@lru_cache(None)
def roll_strip():
    rng = random.Random(11)
    strip = Image.new("RGB", (W, ROWS * (TILE + GAP)), (0, 0, 0))
    prev = []
    for r in range(ROWS):
        row = rng.sample([k for k in ROLL_KEYS if k not in prev], COLS)
        prev = row
        for c, key in enumerate(row):
            im = ImageOps.fit(photo(key), (TILE, TILE), Image.LANCZOS, centering=(0.5, 0.45))
            strip.paste(im, (c * (TILE + GAP), r * (TILE + GAP)))
    return strip


def roll_offset(t):
    return 3900 * eo(t / 3.2) + 90 * t


def scene_roll(t):
    strip = roll_strip()
    v = (roll_offset(t + 1 / FPS) - roll_offset(t)) * 1.0
    taps = [roll_offset(t) + v * k / 4 for k in range(4)] if v > 6 else [roll_offset(t)]
    frames = [np.asarray(strip.crop((0, int(o), W, int(o) + H)), dtype=np.float32) for o in taps]
    img = Image.fromarray(np.mean(frames, axis=0).astype(np.uint8))
    dim = 0.5 + 0.25 * eio((t - 2.4) / 1.0)
    if t > 2.4:
        img = ImageEnhance.Color(img).enhance(1 - 0.8 * eio((t - 2.4) / 1.2))
    img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), dim)
    cv = img.convert("RGBA")
    text(cv, "Recents", SANS_B, 52, WHITE, 60, 175, anchor="lm", alpha=0.9)
    # the counter
    fade = 1 - eio((t - 2.3) / 0.45)
    n = int(round(3412 * eo(t / 1.9)))
    a = eo(t / 0.25) * fade
    text(cv, f"{n:,}", SANS_B, 230, WHITE, W / 2, 820 - 60 * eio((t - 2.3) / 0.45), alpha=a)
    caption(cv, "photos of him this year.", t - 0.45, 1010, size=62, alpha=fade)
    caption(cv, "And I've printed *zero*.", t - 2.6, 930, size=84)
    return cv


# ---------------------------------------------------------------- scenes 2-4: memories (4.8 - 12.0 s)
def memory(key, line, **kb):
    def scene(t):
        cv = ken_burns(key, clamp(t / (BAR + 0.5)), **kb)
        cv.alpha_composite(bottom_shade())
        caption(cv, line, t - 0.25, 1420, size=66)
        add_grain(cv, t)
        return cv
    return scene


scene_grip = memory("baby-finger", "His first grip.", fx=0.42, fy=0.5, z0=1.0, z1=1.1, bw=True)
scene_home = memory("fam-baby", "The night we brought him home.", fx=0.5, fy=0.42, z0=1.04, z1=1.12, dy=-0.02)
scene_sea = memory("fam-water", "His first time at the sea.", fx=0.6, fy=0.5, z0=1.1, z1=1.02)


# ---------------------------------------------------------------- scene 5: the question (12.0 - 14.4 s)
def scene_question(t):
    cv = Image.new("RGBA", (W, H), (8, 8, 8, 255))
    caption(cv, "One day he'll ask what his first year looked like.", t - 0.3, 900, size=92, fname=SERIF,
            maxw=880, stagger=0.13, shadow=0)
    return cv


# ---------------------------------------------------------------- scene 6: the calendar (14.4 - 21.6 s)
SEQ = ["cover", "month-01", "month-02", "month-04", "month-05", "month-06", "month-08", "month-09", "month-12"]
FLIP0, FLIP_EVERY, FLIP_DUR = 0.8, BEAT, 0.42
CAL_H, CAL_C = 1060, (W / 2, 1110)
LC_GROUND = None


def page_geom(slug, page, h):
    src = page_src(slug, page)
    w = round(src.width * h / src.height)
    pad, top = int(h * 0.10), int(h * 0.05)
    return w, pad, top, (w + 2 * pad, h + 2 * pad + top)


def draw_flip_calendar(cv, t, cx, cy, h, scale=1.0, slug="little-chapters", seq=None):
    SEQ_ = seq or SEQ
    k = int(clamp((t - FLIP0) // FLIP_EVERY + 1, 0, len(SEQ_) - 1)) if t >= FLIP0 else 0
    u = t - (FLIP0 + (k - 1) * FLIP_EVERY) if k > 0 else 99
    flipping = k > 0 and u < FLIP_DUR
    under = SEQ_[k]
    m = mock(slug, under, h)
    put(cv, m, cx, cy, scale=scale)
    if flipping:
        top_page = SEQ_[k - 1]
        w, pad, top, size = page_geom(slug, top_page, h)
        e = eio(u / FLIP_DUR)
        ph = max(1, round(h * (1 - e)))
        pg = page_src(slug, top_page).resize((w, ph), Image.BILINEAR)
        pg = ImageEnhance.Brightness(pg).enhance(1 - 0.35 * e).convert("RGBA")
        ox = cx - size[0] * scale / 2 + pad * scale
        oy = cy - size[1] * scale / 2 + (pad + top) * scale
        # shadow the lifting page casts on the next one
        sh = Image.new("RGBA", (w, max(1, int(h * 0.12 * (1 - e)) + 2)), (0, 0, 0, 255))
        put(cv, sh.filter(ImageFilter.GaussianBlur(14)), ox, oy + ph * scale, anchor="lt", alpha=0.14 * (1 - e), scale=scale)
        put(cv, pg, ox, oy, anchor="lt", scale=scale)
        put(cv, rings_layer(w, h), cx, cy, scale=scale)


def scene_calendar(t):
    cv = Image.new("RGBA", (W, H), LC_GROUND + (255,))
    draw_flip_calendar(cv, t, *CAL_C, CAL_H, scale=1 + 0.03 * t / 7.2)
    first = 1 - eio((t - 3.3) / 0.3)
    caption(cv, "So I gave his first year a home.", t - 0.1, 300, size=66, color=INK, maxw=880, alpha=first, shadow=0)
    caption(cv, "Every month. Every *first*.", t - 3.6, 300, size=74, color=INK, shadow=0)
    return cv


# ---------------------------------------------------------------- scene 7: at home (21.6 - 26.4 s)
@lru_cache(None)
def home_backdrop(slug="little-chapters", page="month-05", h=840, room="fam-bed"):
    bg = ImageOps.fit(photo(room), (W, H), Image.LANCZOS, centering=(0.5, 0.4)).filter(ImageFilter.GaussianBlur(34))
    bg = ImageEnhance.Brightness(bg).enhance(1.04)
    bg = Image.blend(bg, Image.new("RGB", (W, H), (236, 222, 204)), 0.25).convert("RGBA")
    # a linen shelf the calendar stands on
    surf = np.zeros((H, W, 4), dtype=np.uint8)
    ys = np.arange(H).reshape(H, 1)
    top_y = 1380
    t_ = np.clip((ys - top_y) / (H - top_y), 0, 1)
    surf[..., 0] = (222 - 40 * t_).astype(np.uint8)
    surf[..., 1] = (204 - 42 * t_).astype(np.uint8)
    surf[..., 2] = (178 - 44 * t_).astype(np.uint8)
    surf[..., 3] = (np.clip((ys - top_y + 6) / 12, 0, 1) * 255).astype(np.uint8)
    bg.alpha_composite(Image.fromarray(surf, "RGBA"))
    # the calendar, its easel base and contact shadow
    w, pad, top, size = page_geom(slug, page, h)
    cx, cy = W / 2, 1385 - (h + pad + top) + size[1] / 2 - 6
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).ellipse((W / 2 - w * 0.62, 1360, W / 2 + w * 0.62, 1430), fill=150)
    lay = Image.new("RGBA", (W, H), (40, 28, 18, 255))
    lay.putalpha(shadow.filter(ImageFilter.GaussianBlur(22)))
    bg.alpha_composite(lay)
    base = Image.new("RGBA", (w + 70, 30), (0, 0, 0, 0))
    ImageDraw.Draw(base).rounded_rectangle((0, 0, w + 69, 29), radius=6, fill=(214, 200, 180, 255))
    put(bg, base, W / 2, 1376)
    put(bg, mock(slug, page, h), cx, cy)
    return bg


def scene_home_shelf(t):
    z = 1 + 0.06 * eio(t / 4.8)
    bg = home_backdrop()
    cw, ch = W / z, H / z
    cv = bg.resize((W, H), Image.BILINEAR, box=(W / 2 - cw / 2, H * 0.55 - ch * 0.55, W / 2 + cw / 2, H * 0.55 + ch * 0.45))
    cv.alpha_composite(top_shade())
    first = 1 - eio((t - 2.2) / 0.3)
    caption(cv, "Now his first year lives on our shelf.", t - 0.2, 320, size=64, maxw=880, alpha=first)
    caption(cv, "We see it *every single morning*.", t - 2.45, 320, size=68, maxw=880)
    add_grain(cv, t)
    return cv


# ---------------------------------------------------------------- scene 8: call to action (26.4 - 31.2 s)
def scene_cta(t):
    cv = Image.new("RGBA", (W, H), WARM + (255,))
    p = eo((t - 0.05) / 0.8)
    put(cv, mock("little-chapters", "cover", 700), W / 2, 760 + 120 * (1 - p), alpha=clamp(p * 2), scale=0.96 + 0.04 * p)
    wordmark(cv, W / 2, 215, 250, 1.0, alpha=eo((t - 0.2) / 0.5))
    a, b, c = (eo((t - s) / 0.5) for s in (0.5, 0.85, 1.2))
    text(cv, "Give their year a home.", SERIF, fit("Give their year a home.", SERIF, 104, 960), INK, W / 2, 1265 + 24 * (1 - a), alpha=a)
    sub = "Personalised 2027 desk calendars. Design yours in minutes."
    text(cv, sub, SANS, fit(sub, SANS, 34, 940), (110, 104, 96), W / 2, 1360 + 18 * (1 - b), alpha=b)
    btn = Image.new("RGBA", (580, 118), (0, 0, 0, 0))
    ImageDraw.Draw(btn).rounded_rectangle((0, 0, 579, 117), radius=59, fill=EMBER + (255,))
    m = text_mask("Create your calendar  →", SANS_B, 38)
    lab = Image.new("RGBA", m.size, INK + (255,))
    lab.putalpha(m)
    btn.alpha_composite(lab, ((btn.width - m.width) // 2, (btn.height - m.height) // 2))
    put(cv, btn, W / 2, 1500, alpha=c, scale=0.92 + 0.08 * c)
    return cv


# ---------------------------------------------------------------- timeline
SCENES = [(0.0, scene_roll), (4.8, scene_grip), (7.2, scene_home), (9.6, scene_sea), (12.0, scene_question),
          (14.4, scene_calendar), (21.6, scene_home_shelf), (26.4, scene_cta)]
FADES = {4.8: 0.3, 7.2: 0.4, 9.6: 0.4, 12.0: 0.6, 14.4: 0.16, 21.6: 0.5, 26.4: 0.5}


def frame(gt):
    starts = [s for s, _ in SCENES]
    for b, d in FADES.items():
        if b - d / 2 <= gt < b + d / 2:
            k = starts.index(b)
            (sa, fa), (sb, fb) = SCENES[k - 1], SCENES[k]
            return Image.blend(fa(gt - sa), fb(gt - sb), eio((gt - (b - d / 2)) / d))
    k = max(i for i, s in enumerate(starts) if gt >= s)
    return SCENES[k][1](gt - starts[k])


# ---------------------------------------------------------------- score
SR = 44100


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def piano(f, dur, vel):
    t = np.arange(int(dur * SR)) / SR
    sig = np.zeros_like(t)
    for k in range(1, 7):
        fk = k * f * np.sqrt(1 + 0.0004 * k * k)
        sig += (1 / k ** 1.4) * np.exp(-t * (0.9 + 0.55 * k) * (f / 440) ** 0.35) * np.sin(2 * np.pi * fk * t)
    sig *= np.minimum(1, t / 0.003) * vel
    return sig


def score(path, bars=None, melody=None, ticks=True, pops=(), flips=None):
    n = int(SR * DUR)
    keys, strings, fx = np.zeros(n), np.zeros(n), np.zeros(n)
    rng = np.random.default_rng(5)

    def add(buf, start, sig):
        i0 = int(start * SR)
        if i0 < n:
            sig = sig[: n - i0]
            buf[i0 : i0 + len(sig)] += sig

    Am, F, C, G, Em = [45, 52, 57, 60, 64], [41, 48, 53, 57, 60], [48, 55, 60, 64, 67], [43, 50, 55, 59, 62], [40, 47, 52, 55, 59]
    bars = bars or [Am, F, C, G, Am, F, C, G, Am, F, G, C, C]
    melody = melody if melody is not None else {6: [76, 74, 72], 7: [71, None, 67], 8: [72, 71, 69], 9: [69, None, 72], 10: [74, 71, None], 11: [72, None, None]}
    for b, ch in enumerate(bars):
        s = b * BAR
        if s >= DUR:
            break
        quiet = b == 5  # the question on black: one held chord
        end = b >= 11
        add(keys, s, piano(midi(ch[0] - 12 if ch[0] > 44 else ch[0]), 3.2, 0.33 if not quiet else 0.26))
        if quiet or end:
            for m in ch[1:]:
                add(keys, s + 0.03 * ch.index(m), piano(midi(m + 12), 4.0, 0.12))
            if end and b == 11:
                for j, m in enumerate(x + 24 for x in ch[2:5]):  # chime: the end chord, two octaves up
                    add(keys, s + 1.6 + j * 0.16, piano(midi(m), 3.0, 0.06))
            continue
        arp = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[4] + 12, ch[3] + 12, ch[2] + 12]
        vel = 0.10 if b < 2 else 0.13
        for e, m in enumerate(arp):
            add(keys, s + e * BEAT / 2, piano(midi(m), 1.6, vel * (1.15 if e == 0 else 1.0)))
        for j, m in enumerate(melody.get(b, [])):
            if m:
                add(keys, s + j * BEAT + 0.01, piano(midi(m), 2.2, 0.2))
        if b >= 6:  # strings swell in when the calendar appears
            length = BAR + 1.0
            tt = np.arange(int(length * SR)) / SR
            env = np.minimum(1, tt / 0.9) * np.minimum(1, (length - tt) / 1.0) * (0.6 + 0.4 * min(1, (b - 6) / 3))
            for m in ch[1:4]:
                f = midi(m + 12)
                for det in (-0.003, 0.0, 0.003):
                    add(strings, s, 0.016 * env * np.sin(2 * np.pi * f * (1 + det) * tt + rng.uniform(0, 6.28)))
    # the end chord rings out under the CTA
    tt = np.arange(int((DUR - 26.4) * SR)) / SR
    env = np.minimum(1, tt / 0.6) * np.minimum(1, (DUR - 26.4 - tt) / 2.0)
    for m in bars[-1][1:]:
        add(strings, 26.4, 0.02 * env * np.sin(2 * np.pi * midi(m + 12) * tt))
    # counter ticks while the number runs up
    tick_t = 0.0 if ticks else 99.0
    while tick_t < 1.9:
        tb = np.arange(int(0.018 * SR)) / SR
        add(fx, tick_t, 0.05 * np.exp(-tb / 0.004) * np.sin(2 * np.pi * 2600 * tb))
        tick_t += 0.05 + 0.12 * (tick_t / 1.9) ** 2
    # a soft low swell into the calendar, and a page turn on every flip
    tb = np.arange(int(1.6 * SR)) / SR
    add(fx, 14.4, 0.28 * np.exp(-tb / 0.5) * np.sin(2 * np.pi * (42 + 30 * np.exp(-tb / 0.08)) * tb))
    for when in (flips if flips is not None else [14.4 + FLIP0 + (i - 1) * FLIP_EVERY for i in range(1, len(SEQ))]):
        tp = np.arange(int(0.3 * SR)) / SR
        noise = rng.standard_normal(len(tp))
        noise = np.convolve(noise, np.ones(4) / 4, mode="same") - np.convolve(noise, np.ones(40) / 40, mode="same")
        add(fx, when, 0.09 * np.sin(np.pi * np.clip(tp / 0.24, 0, 1)) ** 1.5 * noise)
    for when in pops:  # message pop
        tp = np.arange(int(0.12 * SR)) / SR
        add(fx, when, 0.11 * np.exp(-tp / 0.03) * np.sin(2 * np.pi * (880 + 500 * np.exp(-tp / 0.01)) * tp))
    dry = keys + strings + fx
    # room reverb: convolve with a short decaying noise tail
    ir_t = np.arange(int(2.2 * SR)) / SR
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.55)
    ir = np.convolve(ir, np.ones(12) / 12, mode="same")
    ir[0] = 0
    size = 1 << int(np.ceil(np.log2(n + len(ir))))
    wet = np.fft.irfft(np.fft.rfft(keys + strings, size) * np.fft.rfft(ir, size), size)[:n]
    wet *= 0.22 * np.max(np.abs(keys + strings)) / (np.max(np.abs(wet)) + 1e-9)
    mix = dry + wet
    mix = np.tanh(mix * 1.2)
    mix *= 0.89 / np.max(np.abs(mix))
    fade = np.minimum(1, (DUR - np.arange(n) / SR) / 0.8)
    pcm = (mix * fade * 32767).astype(np.int16)
    right = np.concatenate([np.zeros(int(0.012 * SR), dtype=np.int16), pcm])[:n]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, right]).tobytes())


def main():
    global LC_GROUND
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", default="")
    ap.add_argument("--out", default=str(OUT / "everfold-his-first-year-reel.mp4"))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    LC_GROUND = ground("little-chapters")
    if args.stills:
        d = OUT / "stills"
        d.mkdir(exist_ok=True)
        for s in args.stills.split(","):
            frame(float(s)).convert("RGB").save(d / f"r{float(s):05.2f}.png")
        print("stills in", d)
        return
    import imageio_ffmpeg

    wav = OUT / "reel-score.wav"
    score(wav)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(frame(i / FPS).convert("RGB").tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    wav.unlink(missing_ok=True)
    frame(1.6).convert("RGB").save(OUT / "reel-cover.jpg", quality=92)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
