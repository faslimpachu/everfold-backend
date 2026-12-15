"""Production preflight: must pass (no errors) before a production PDF is generated."""
from __future__ import annotations

import re

from django.conf import settings
from django.utils import timezone
from reportlab.pdfbase import pdfmetrics

from apps.designs.validation import check_complete
from common.fonts import font_file
from common.storage import StorageError, private_storage

from .geometry import effective_dpi, pt_to_mm, resolve_text
from .text_layout import SINGLE_LINE_BINDINGS, fit_single_line_size
from .pdf import RenderError, font_name, wrap_lines

MALAYALAM = re.compile(r"[ഀ-ൿ]")


def _issue(level: str, code: str, message: str, page_index=None, element_id=None) -> dict:
    return {"level": level, "code": code, "message": message, "page": page_index, "element": element_id}


def run_preflight(document: dict, assets: dict, print_spec: dict | None = None, *, check_files: bool = True) -> dict:
    issues: list[dict] = []
    page = document.get("page", {})
    W, H, s, b = page.get("widthMm", 0), page.get("heightMm", 0), page.get("safeMm", 0), page.get("bleedMm", 0)

    if W <= 0 or H <= 0:
        issues.append(_issue("error", "invalid_page_size", "Page dimensions are invalid"))
    if print_spec and (abs(W - print_spec.get("widthMm", W)) > 0.5 or abs(H - print_spec.get("heightMm", H)) > 0.5):
        issues.append(_issue("error", "page_size_mismatch", f"Design is {W}×{H} mm but the product is {print_spec.get('widthMm')}×{print_spec.get('heightMm')} mm"))
    if print_spec:
        if print_spec.get("orientation") and page.get("orientation") and print_spec["orientation"] != page["orientation"]:
            issues.append(_issue("error", "orientation_mismatch", f"Design is {page['orientation']} but the product is {print_spec['orientation']}"))
        want = print_spec.get("formatCode")
        have = (document.get("product") or {}).get("formatCode")
        if want and have and want != have and have not in LEGACY_ALIASES.get(want, ()):
            issues.append(_issue("warning", "format_mismatch", f"Design was made for {have}, the product is {want}"))
    for problem in check_complete(document):
        issues.append(_issue("error", "missing_month", problem))
    issues.extend(_sequence_issues(document))
    bind = float(page.get("bindingMm") or 0) if page.get("bindingPosition", "top") != "none" else 0.0
    bind_left = page.get("bindingPosition") == "left"

    def in_binding(el) -> bool:
        if bind <= 0:
            return False
        return el["x"] < bind - 0.01 if bind_left else el["y"] < bind - 0.01

    storage = private_storage()
    for page_index, pg in enumerate(document.get("pages", [])):
        if pg.get("kind") == "month" and not any(e["type"] == "calendarGrid" for e in pg["elements"]):
            issues.append(_issue("error", "missing_calendar", "Month page has no calendar grid", page_index))
        for el in pg["elements"]:
            if el.get("hidden"):
                continue
            t = el["type"]
            if t == "image":
                if not el.get("assetId"):
                    if el.get("placeholder"):
                        issues.append(_issue("warning", "empty_photo", "Empty photo frame will print blank", page_index, el["id"]))
                    continue
                asset = assets.get(el["assetId"])
                if asset is None:
                    issues.append(_issue("error", "missing_image", "Photo record not found", page_index, el["id"]))
                    continue
                if check_files:
                    try:
                        if not storage.exists(asset.original_key):
                            raise StorageError("missing")
                    except StorageError:
                        issues.append(_issue("error", "missing_image", "Original photo file is missing", page_index, el["id"]))
                        continue
                dpi = effective_dpi(asset.width, asset.height, el["width"], el["height"], el["crop"])
                if dpi < settings.PRINT_MIN_DPI_ERROR:
                    issues.append(_issue("error", "low_resolution", f"Photo resolution too low for print ({dpi} DPI)", page_index, el["id"]))
                elif dpi < settings.PRINT_MIN_DPI_WARNING:
                    issues.append(_issue("warning", "low_resolution", f"Photo may print soft ({dpi} DPI)", page_index, el["id"]))
                # A photo touching the trim edge must extend into the bleed, or a white sliver may show.
                for edge, touches, bleeds in (
                    ("left", abs(el["x"]) < 0.01, el["x"] <= -b + 0.01),
                    ("top", abs(el["y"]) < 0.01, el["y"] <= -b + 0.01),
                    ("right", abs(el["x"] + el["width"] - W) < 0.01, el["x"] + el["width"] >= W + b - 0.01),
                    ("bottom", abs(el["y"] + el["height"] - H) < 0.01, el["y"] + el["height"] >= H + b - 0.01),
                ):
                    if touches and not bleeds:
                        issues.append(_issue("warning", "missing_bleed", f"Photo meets the {edge} trim edge without bleed", page_index, el["id"]))
            elif t == "text":
                text = resolve_text(el, pg, document)
                if not text.strip():
                    continue
                weight = el.get("fontWeight", "normal")
                if font_file(el["fontFamily"], weight) is None:
                    issues.append(_issue("error", "missing_font", f"Font '{el['fontFamily']}' is not installed on the renderer", page_index, el["id"]))
                    continue
                if MALAYALAM.search(text) and not settings.PRINT_COMPLEX_SCRIPT_SHAPING:
                    issues.append(_issue("error", "complex_script", "Malayalam text needs complex-script shaping, which is not enabled on the renderer",
                                         page_index, el["id"]))
                    continue
                try:
                    fname = font_name(el["fontFamily"], weight)
                except RenderError:
                    issues.append(_issue("error", "missing_font", f"Font '{el['fontFamily']}' could not be loaded", page_index, el["id"]))
                    continue
                if el.get("binding") in SINGLE_LINE_BINDINGS:  # printed on one line, shrunk to fit (see pdf._draw_text_block)
                    size = pt_to_mm(fit_single_line_size(text, el["fontFamily"], weight, el["fontSize"], el.get("letterSpacing", 0), el["width"]))
                    lines = [text]
                else:
                    size = pt_to_mm(el["fontSize"])
                    lines = wrap_lines(text, fname, size, el["width"], pt_to_mm(el.get("letterSpacing", 0)))
                height = len(lines) * size * el.get("lineHeight", 1.2)
                widest = max(pdfmetrics.stringWidth(line, fname, size) for line in lines)
                if height > el["height"] * 1.15 or widest > el["width"] * 1.02:
                    issues.append(_issue("warning", "text_overflow", "Text is larger than its box", page_index, el["id"]))
                if el["x"] < s or el["y"] < s or el["x"] + el["width"] > W - s or el["y"] + el["height"] > H - s:
                    issues.append(_issue("warning", "outside_safe_area", "Text extends outside the safe area and may be trimmed", page_index, el["id"]))
                elif in_binding(el):
                    issues.append(_issue("warning", "in_binding_area", "Text sits in the binding area and may be punched through", page_index, el["id"]))
            elif t == "calendarGrid":
                family = el["style"]["fontFamily"]
                if font_file(family, el["style"].get("fontWeight", "normal")) is None or font_file(family, "bold") is None:
                    issues.append(_issue("error", "missing_font", f"Calendar font '{family}' is not installed on the renderer", page_index, el["id"]))
                if document["calendar"]["locale"] == "ml" and not settings.PRINT_COMPLEX_SCRIPT_SHAPING:
                    issues.append(_issue("error", "complex_script", "Malayalam calendar labels need complex-script shaping", page_index, el["id"]))
                elif not settings.PRINT_COMPLEX_SCRIPT_SHAPING:
                    prefix = f"{document['calendar']['year']}-{int(el.get('month') or 1):02d}-"
                    for ev in document.get("events", []):
                        on_month = ev["date"][4:8] == prefix[4:] if ev.get("recurring") else ev["date"].startswith(prefix)
                        if on_month and MALAYALAM.search(ev.get("title", "")):
                            issues.append(_issue("error", "complex_script",
                                                 f"Special date '{ev['title']}' is in Malayalam, which needs complex-script shaping to print", page_index, el["id"]))
                if el["x"] < s - 0.01 or el["y"] < s - 0.01 or el["x"] + el["width"] > W - s + 0.01 or el["y"] + el["height"] > H - s + 0.01:
                    issues.append(_issue("warning", "outside_safe_area", "Calendar grid extends outside the safe area", page_index, el["id"]))
                elif in_binding(el):
                    issues.append(_issue("warning", "in_binding_area", "Calendar grid sits in the binding area", page_index, el["id"]))
            if el["x"] + el["width"] < -b or el["y"] + el["height"] < -b or el["x"] > W + b or el["y"] > H + b:
                issues.append(_issue("warning", "off_page", "Element is entirely off the page", page_index, el["id"]))

    errors = [i for i in issues if i["level"] == "error"]
    warnings = [i for i in issues if i["level"] == "warning"]
    flagged = {i["code"] for i in issues}
    checks = [c for c in PASSED_CHECKS if not (set(c["codes"]) & flagged)]
    return {"passed": not errors, "errors": errors, "warnings": warnings,
            "checks_passed": [{"code": c["key"], "message": c["label"]} for c in checks], "checked_at": timezone.now().isoformat()}


# Decorative images and backgrounds may run into the bleed and binding band: only text and calendar grids are checked there.
LEGACY_ALIASES = {"A5_LANDSCAPE": ("DESK",)}
MONTH_ORDER = list(range(1, 13))
PASSED_CHECKS = [
    {"key": "page_size", "label": "Page size and orientation match the product", "codes": ["invalid_page_size", "page_size_mismatch", "orientation_mismatch", "format_mismatch"]},
    {"key": "pages", "label": "Cover and all twelve months are present, in order", "codes": ["missing_month", "missing_calendar", "page_order"]},
    {"key": "photos", "label": "Photos are present and sharp enough to print", "codes": ["missing_image", "low_resolution", "empty_photo"]},
    {"key": "fonts", "label": "All fonts are available to the renderer", "codes": ["missing_font", "complex_script"]},
    {"key": "safe_area", "label": "Text and calendars are inside the safe area and clear of the binding", "codes": ["outside_safe_area", "in_binding_area", "text_overflow"]},
    {"key": "bleed", "label": "Edge-to-edge photos extend into the bleed", "codes": ["missing_bleed"]},
    {"key": "on_page", "label": "No elements are lost off the page", "codes": ["off_page"]},
]


def _sequence_issues(document: dict) -> list[dict]:
    """Calendars: the cover comes first and months run January → December (extra pages may sit anywhere)."""
    pages = document.get("pages", [])
    months = [p.get("month") for p in pages if p.get("kind") == "month"]
    if not months:
        return []
    out = []
    covers = [i for i, p in enumerate(pages) if p.get("kind") == "cover"]
    if covers and covers[0] != 0:
        out.append(_issue("warning", "page_order", "The cover is not the first page", covers[0]))
    if months != sorted(months):
        out.append(_issue("error", "page_order", "Month pages are out of order"))
    return out
