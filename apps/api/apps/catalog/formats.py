"""Format geometry helpers: physical millimetres are authoritative; pixels are derived from them."""
from __future__ import annotations

MM_PER_INCH = 25.4


def mm_to_px(mm: float, dpi: int) -> int:
    return round(float(mm) / MM_PER_INCH * dpi)


def px_to_mm(px: float, dpi: int) -> float:
    return float(px) / dpi * MM_PER_INCH


def aspect_ratio(width_mm: float, height_mm: float) -> float:
    return float(width_mm) / float(height_mm)


def geometry(spec: dict) -> dict:
    """Trim/bleed/safe/binding boxes (mm, origin at the trim's top-left) and pixel sizes for a page spec."""
    w, h, b, s, dpi = (float(spec["widthMm"]), float(spec["heightMm"]), float(spec.get("bleedMm", 0)),
                       float(spec.get("safeMm", 0)), int(spec.get("dpi", 300)))
    binding = float(spec.get("bindingMm", 0) or 0)
    pos = spec.get("bindingPosition", "top")
    safe = {"x": s, "y": s, "width": w - 2 * s, "height": h - 2 * s}
    binding_box = None
    if binding > 0 and pos == "top":
        binding_box = {"x": 0.0, "y": 0.0, "width": w, "height": binding}
        top = max(s, binding)
        safe = {"x": s, "y": top, "width": w - 2 * s, "height": h - top - s}
    elif binding > 0 and pos == "left":
        binding_box = {"x": 0.0, "y": 0.0, "width": binding, "height": h}
        left = max(s, binding)
        safe = {"x": left, "y": s, "width": w - left - s, "height": h - 2 * s}
    return {
        "trim": {"x": 0.0, "y": 0.0, "width": w, "height": h},
        "bleed": {"x": -b, "y": -b, "width": w + 2 * b, "height": h + 2 * b},
        "safe": safe,
        "binding": binding_box,
        "trimPx": [mm_to_px(w, dpi), mm_to_px(h, dpi)],
        "bleedPx": [mm_to_px(w + 2 * b, dpi), mm_to_px(h + 2 * b, dpi)],
        "aspectRatio": aspect_ratio(w, h),
    }
