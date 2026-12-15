"""
Python twin of packages/design-core/src/text-layout.ts. Keep in sync.

Measures text with the advance widths in packages/design-core/src/font-metrics.json (generated from
the same TTFs the PDF embeds), and makes the same wrap / shrink / ellipsis decisions as the editor.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from functools import lru_cache

from django.conf import settings

PT_TO_MM = 25.4 / 72
EPS = 1e-6
ELLIPSIS = "…"
DEFAULT_FAMILY = "Inter"


def js_round(x: float) -> float:
    """Math.round semantics (half up), not Python's banker's rounding."""
    return math.floor(x + 0.5)


@lru_cache(maxsize=4)
def _metrics_for(path: str, mtime_ns: int) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _metrics() -> dict:
    """Cached per file version, so regenerated metrics apply without a restart."""
    path = Path(settings.FONT_MANIFEST).parent / "font-metrics.json"
    return _metrics_for(str(path), path.stat().st_mtime_ns)


def _font(family: str, weight: str) -> dict:
    m = _metrics()
    fam = m.get(family) or m[DEFAULT_FAMILY]
    return fam.get(weight) or fam.get("normal") or m[DEFAULT_FAMILY]["normal"]


def measure_text(text: str, family: str, size_pt: float, weight: str = "normal", letter_spacing: float = 0) -> float:
    f = _font(family, weight)
    widths, fallback = f["widths"], f["fallback"]
    units = sum(widths.get(ch, fallback) for ch in text)
    size_mm = size_pt * PT_TO_MM
    return (units / f["upm"]) * size_mm + max(0, len(text) - 1) * letter_spacing * size_mm


def _ellipsize(line: str, width: float, measure) -> str:
    if measure(line) <= width + EPS:
        return line
    chars = list(line)
    while chars and measure("".join(chars).rstrip() + ELLIPSIS) > width + EPS:
        chars.pop()
    return "".join(chars).rstrip() + ELLIPSIS if chars else ELLIPSIS


def _wrap(text: str, width: float, measure) -> list[str]:
    lines: list[str] = []
    for paragraph in re.split(r"\r?\n", text):
        line = ""
        for word in [w for w in re.split(r"\s+", paragraph) if w]:
            candidate = f"{line} {word}" if line else word
            if measure(candidate) <= width + EPS:
                line = candidate
                continue
            if line:
                lines.append(line)
            if measure(word) <= width + EPS:
                line = word
                continue
            part = ""
            for ch in word:
                if part and measure(part + ch) > width + EPS:
                    lines.append(part)
                    part = ch
                else:
                    part += ch
            line = part
        lines.append(line)
    return [l for i, l in enumerate(lines) if l or i == 0]


def layout_text(text: str, *, width: float, height: float, font_family: str, size_pt: float, font_weight: str = "normal",
                min_size_pt: float | None = None, max_lines: int = 2, line_height: float = 1.15, letter_spacing: float = 0,
                overflow: str = "shrink") -> dict:
    max_lines_opt = 1 if overflow == "ellipsis" else max(1, max_lines)
    clean = re.sub(r"\s+", " ", text).strip()

    def attempt(size: float) -> dict:
        def measure(s: str) -> float:
            return measure_text(s, font_family, size, font_weight, letter_spacing)

        pitch = size * PT_TO_MM * line_height
        room = max(1, math.floor((height + EPS) / pitch))
        limit = min(max_lines_opt, room)
        lines = [clean] if overflow == "ellipsis" else _wrap(clean, width, measure)
        fits = len(lines) <= limit and all(measure(l) <= width + EPS for l in lines)
        return {"lines": lines, "fits": fits, "max_lines": limit, "pitch": pitch, "measure": measure}

    size = size_pt
    result = attempt(size)
    if not result["fits"] and overflow == "shrink":
        minimum = min(size_pt, min_size_pt if min_size_pt is not None else size_pt * 0.7)
        s = size_pt - 0.25
        while s >= minimum - EPS:
            size = js_round(s * 100) / 100
            result = attempt(size)
            if result["fits"]:
                break
            s -= 0.25
    if result["fits"]:
        return {"sizePt": size, "lines": result["lines"], "lineHeightMm": result["pitch"], "truncated": False}
    kept = result["lines"][: result["max_lines"]]
    rest = " ".join(result["lines"][result["max_lines"]:])
    last = f"{kept[-1] if kept else ''} {rest}".strip() if rest else (kept[-1] if kept else "")
    kept[-1] = _ellipsize(last, width, result["measure"])
    lines = [_ellipsize(l, width, result["measure"]) if i < len(kept) - 1 else l for i, l in enumerate(kept)]
    return {"sizePt": size, "lines": lines, "lineHeightMm": result["pitch"], "truncated": True}


SINGLE_LINE_BINDINGS = ("monthName", "year", "monthYear", "yearStart", "yearEnd", "monthNumber", "monthShort")


def fit_single_line_size(text: str, family: str, weight: str, size_pt: float, letter_spacing_pt: float, width_mm: float) -> float:
    """Twin of fitSingleLineSize (packages/design-core/src/text-layout.ts): one line, shrunk to fit the box width."""
    chars = len(text)
    if not chars or width_mm <= 0:
        return size_pt
    advance = measure_text(text, family, size_pt, weight, 0)
    avail = width_mm - max(0.0, letter_spacing_pt) * PT_TO_MM * chars
    if advance <= avail + EPS:
        return size_pt
    if avail <= 0 or advance <= 0:
        return max(1.0, size_pt * 0.25)
    return max(1.0, math.floor(((size_pt * avail * 0.98) / advance) * 100) / 100)
