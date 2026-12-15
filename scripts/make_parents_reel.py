"""EVERFOLD storytelling reel: "Send them the year" (gift to parents). 1080x1920, 31.2 s, 30 fps.

Story: a grown-up child living far from home. Amma asks for photos of the grandchildren; her phone is
full. Three cuts of what they are missing, a quiet line on black, then the Golden Hours calendar
flipping ("But they can turn a page."), the reply from Amma with a photo of it by the window, and the
call to action. Same toolkit and 3/4 piano score as make_story_reel.py, in D major.

    PYTHONPATH=<dir with imageio_ffmpeg + PyMuPDF> python scripts/make_parents_reel.py [--stills 1,3.5,...]
"""
from __future__ import annotations

import argparse
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from make_ad_video import EMBER, INK, OUT, SANS, SANS_B, SERIF, WARM, WHITE, H, W, clamp, eio, eo, fit, font, ground, mock, put, text, text_mask, wordmark
from make_story_reel import (BAR, FLIP0, FLIP_EVERY, FPS, DUR, add_grain, bottom_shade, caption, draw_flip_calendar,
                             home_backdrop, ken_burns, score)

CHAT_BG, HEAD_BG, IN_BUB = (14, 16, 18), (24, 26, 29), (40, 43, 47)
SEQ = ["cover", "month-01", "month-02", "month-03", "month-04", "month-06", "month-07", "month-09", "month-12"]


# ---------------------------------------------------------------- chat UI (brand-neutral, not any real app)
def header(cv):
    bar = Image.new("RGBA", (W, 290), HEAD_BG + (255,))
    d = ImageDraw.Draw(bar)
    d.ellipse((120, 132, 230, 242), fill=(198, 164, 124, 255))
    m = text_mask("A", SANS_B, 54)
    av = Image.new("RGBA", m.size, INK + (255,))
    av.putalpha(m)
    bar.alpha_composite(av, (175 - m.width // 2, 187 - m.height // 2))
    cv.alpha_composite(bar)
    text(cv, "‹", SANS, 96, WHITE, 66, 182)
    text(cv, "Amma", SANS_B, 56, WHITE, 262, 168, anchor="lm")
    text(cv, "online", SANS, 32, (150, 156, 162), 262, 218, anchor="lm")


@lru_cache(None)
def bubble(msg, outgoing, size=58, maxw=800):
    f = font(SANS, size)
    lines, cur = [], ""
    for wd in msg.split():
        trial = (cur + " " + wd).strip()
        if cur and f.getlength(trial) > maxw:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    lines.append(cur)
    px, py, lh = 46, 34, size * 1.3
    w = int(max(f.getlength(l) for l in lines) + 2 * px)
    h = int(len(lines) * lh + 2 * py - (lh - size * 1.1))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=46, fill=(EMBER if outgoing else IN_BUB) + (255,))
    for i, l in enumerate(lines):
        d.text((px, py + i * lh - size * 0.12), l, font=f, fill=INK if outgoing else (240, 240, 240))
    return img


def typing(t):
    img = Image.new("RGBA", (190, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 189, 109), radius=46, fill=IN_BUB + (255,))
    for i in range(3):
        a = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(t * 9 - i * 0.9))
        d.ellipse((55 + i * 40 - 12, 55 - 12, 55 + i * 40 + 12, 55 + 12), fill=(200, 200, 200, int(255 * a)))
    return img


@lru_cache(None)
def calendar_photo():
    """Amma's photo: the Golden Hours calendar on a table by the window."""
    room = home_backdrop("golden-hours", "month-01", 500, "fam-sofa")
    shot = room.crop((540 - 400, 590, 540 + 400, 590 + 960)).resize((600, 720), Image.LANCZOS)
    frame = Image.new("RGBA", (616, 736), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle((0, 0, 615, 735), radius=36, fill=IN_BUB + (255,))
    mask = Image.new("L", (600, 720), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 599, 719), radius=30, fill=255)
    frame.paste(shot.convert("RGB"), (8, 8), mask)
    return frame


def chat(messages, t, y0=370, gap=30):
    """messages: (time, 'in' | 'out' | 'photo', content, typing_from or None)."""
    cv = Image.new("RGBA", (W, H), CHAT_BG + (255,))
    header(cv)
    y = y0
    for when, kind, content, typing_from in messages:
        if typing_from is not None and typing_from <= t < when:
            put(cv, typing(t), 48, y, anchor="lt")
            break
        if t < when:
            break
        img = calendar_photo() if kind == "photo" else bubble(content, kind == "out")
        p = eo((t - when) / 0.28)
        x, anchor = (W - 48, "rt") if kind == "out" else (48, "lt")
        put(cv, img, x, y + 18 * (1 - p), anchor=anchor, alpha=clamp(p * 1.6), scale=0.94 + 0.06 * p)
        y += img.height + gap
    return cv


CHAT1 = [(0.75, "in", "Mone, send photos of the kids.", 0.15),
         (1.75, "out", "Sent you 47 photos!", None),
         (2.9, "in", "Phone says storage full. Can't open any.", 2.2)]
CHAT2 = [(0.3, "photo", None, None),
         (1.5, "in", "Got it, mone. It's by the window.", 0.85),
         (3.0, "in", "Appa checks it every morning. Says the kids look taller.", 2.2)]


def scene_chat1(t):
    cv = chat(CHAT1, t)
    caption(cv, "Sound familiar?", t - 3.75, 1480, size=76)
    return cv


def scene_chat2(t):
    return chat(CHAT2, t)


# ---------------------------------------------------------------- memories, question, calendar, CTA
def memory(key, line, **kb):
    def scene(t):
        cv = ken_burns(key, clamp(t / (BAR + 0.5)), **kb)
        cv.alpha_composite(bottom_shade())
        caption(cv, line, t - 0.25, 1420, size=66)
        add_grain(cv, t)
        return cv
    return scene


scene_home = memory("kerala-houseboat", "Home is a 4-hour flight away.", fx=0.47, fy=0.5, z0=1.0, z1=1.09)
scene_birthdays = memory("fam-four", "They've missed every birthday this year.", fx=0.5, fy=0.45, z0=1.08, z1=1.0)
scene_firsts = memory("baby-hand", "Every first step. Every first word.", fx=0.5, fy=0.55, z0=1.0, z1=1.1)


def scene_question(t):
    cv = Image.new("RGBA", (W, H), (8, 8, 8, 255))
    caption(cv, "They can't scroll through our life.", t - 0.3, 900, size=96, fname=SERIF, maxw=860, stagger=0.13, shadow=0)
    return cv


GH_GROUND = None


def scene_calendar(t):
    cv = Image.new("RGBA", (W, H), GH_GROUND + (255,))
    draw_flip_calendar(cv, t, W / 2, 1080, 640, scale=1 + 0.03 * t / 7.2, slug="golden-hours", seq=SEQ)
    first = 1 - eio((t - 3.3) / 0.3)
    caption(cv, "But they can *turn a page*.", t - 0.1, 330, size=76, color=INK, maxw=900, alpha=first, shadow=0)
    caption(cv, "Every grandchild. Every birthday. *Right there.*", t - 3.6, 330, size=66, color=INK, maxw=900, shadow=0)
    return cv


def scene_cta(t):
    cv = Image.new("RGBA", (W, H), WARM + (255,))
    p = eo((t - 0.05) / 0.8)
    put(cv, mock("golden-hours", "cover", 560), W / 2, 780 + 120 * (1 - p), alpha=clamp(p * 2), scale=0.96 + 0.04 * p)
    wordmark(cv, W / 2, 215, 250, 1.0, alpha=eo((t - 0.2) / 0.5))
    a, b, c = (eo((t - s) / 0.5) for s in (0.5, 0.85, 1.2))
    text(cv, "Send them the year.", SERIF, fit("Send them the year.", SERIF, 108, 960), INK, W / 2, 1265 + 24 * (1 - a), alpha=a)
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


SCENES = [(0.0, scene_chat1), (4.8, scene_home), (7.2, scene_birthdays), (9.6, scene_firsts), (12.0, scene_question),
          (14.4, scene_calendar), (21.6, scene_chat2), (26.4, scene_cta)]
FADES = {4.8: 0.3, 7.2: 0.4, 9.6: 0.4, 12.0: 0.6, 14.4: 0.16, 21.6: 0.4, 26.4: 0.5}


def frame(gt):
    starts = [s for s, _ in SCENES]
    for b, d in FADES.items():
        if b - d / 2 <= gt < b + d / 2:
            k = starts.index(b)
            (sa, fa), (sb, fb) = SCENES[k - 1], SCENES[k]
            return Image.blend(fa(gt - sa), fb(gt - sb), eio((gt - (b - d / 2)) / d))
    k = max(i for i, s in enumerate(starts) if gt >= s)
    return SCENES[k][1](gt - starts[k])


# D major: Bm - G - D - A, resolving to D on the end card
Bm, G, D, A = [47, 54, 59, 62, 66], [43, 50, 55, 59, 62], [50, 57, 62, 66, 69], [45, 52, 57, 61, 64]
BARS = [Bm, G, D, A, Bm, G, D, A, Bm, G, A, D, D]
MELODY = {6: [78, 76, 74], 7: [73, None, 69], 8: [74, 73, 71], 9: [71, None, 74], 10: [76, 73, None]}
POPS = [w for w, *_ in CHAT1] + [21.6 + w for w, *_ in CHAT2]
FLIPS = [14.4 + FLIP0 + i * FLIP_EVERY for i in range(len(SEQ) - 1)]


def main():
    global GH_GROUND
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", default="")
    ap.add_argument("--out", default=str(OUT / "everfold-send-them-the-year-reel.mp4"))
    args = ap.parse_args()
    GH_GROUND = ground("golden-hours")
    if args.stills:
        d = OUT / "stills"
        d.mkdir(parents=True, exist_ok=True)
        for s in args.stills.split(","):
            frame(float(s)).convert("RGB").save(d / f"p{float(s):05.2f}.png")
        print("stills in", d)
        return
    import imageio_ffmpeg

    wav = OUT / "parents-score.wav"
    score(wav, bars=BARS, melody=MELODY, ticks=False, pops=POPS, flips=FLIPS)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        proc.stdin.write(frame(i / FPS).convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    wav.unlink(missing_ok=True)
    frame(3.6).convert("RGB").save(OUT / "parents-reel-cover.jpg", quality=92)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
