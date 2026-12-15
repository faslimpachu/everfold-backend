"""
Production PDF renderer (server side, never a browser screenshot).

- Page size = trim + bleed on every side, TrimBox/BleedBox set for the printer.
- Photos are taken from the ORIGINAL uploads, cropped exactly like the preview and
  resampled to the partner's print DPI (never upsampled).
- Fonts are embedded from the same TTF files the browser preview uses.
- Coordinates: the page is drawn in millimetres with a y-down transform so the
  document coordinates map 1:1 (see `_page_transform`).
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field

from PIL import Image, ImageCms, ImageEnhance, ImageOps
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from common.fonts import font_file
from common.storage import private_storage

from .pattern import pattern_primitives
from .geometry import compute_crop_rect, compute_grid_primitives, pt_to_mm, resolve_text, rotated_size, shape_polygon
from .text_layout import SINGLE_LINE_BINDINGS, fit_single_line_size

logger = logging.getLogger(__name__)
MM = 72 / 25.4  # points per millimetre


class RenderError(Exception):
    pass


@dataclass
class RenderOptions:
    dpi: int = 300
    output_intent: str = "rgb"
    icc_profile_path: str = ""
    title: str = ""
    holidays: list[dict] = field(default_factory=list)


_registered: set[str] = set()


def font_name(family: str, weight: str) -> str:
    key = f"{family.replace(' ', '')}-{weight}"
    if key in _registered:
        return key
    path = font_file(family, weight)
    if path is None:
        raise RenderError(f"Font file missing for {family} ({weight})")
    pdfmetrics.registerFont(TTFont(key, str(path)))
    _registered.add(key)
    return key


def _color(value: str):
    return HexColor(value[:7]) if value else None


def apply_adjust(img: Image.Image, adj: dict | None) -> Image.Image:
    """Same pipeline as design-core adjustPixel: brightness/contrast → saturation → sepia."""
    if not adj or not any([adj.get("brightness"), adj.get("contrast"), adj.get("saturation"), adj.get("sepia")]):
        return img
    k = 1 + float(adj.get("brightness", 0))
    c = 1 + float(adj.get("contrast", 0))
    img = img.point(lambda v: max(0, min(255, round((v * k - 128) * c + 128))))
    if adj.get("saturation"):
        img = ImageEnhance.Color(img).enhance(1 + float(adj["saturation"]))
    if adj.get("sepia"):
        img = img.convert("RGB", (0.393, 0.769, 0.189, 0, 0.349, 0.686, 0.168, 0, 0.272, 0.534, 0.131, 0))
    return img


def _polygon_path(c, pts: list[float]):
    path = c.beginPath()
    path.moveTo(pts[0], pts[1])
    for i in range(2, len(pts), 2):
        path.lineTo(pts[i], pts[i + 1])
    path.close()
    return path


def _svg_path(c, d: str, w: float, h: float, vb: list[float]):
    """Convert an SVG path (viewBox units) to a ReportLab path scaled into w×h (mm)."""
    from svgelements import Arc, Close, CubicBezier, Line, Move, Path, QuadraticBezier

    sx, sy = w / float(vb[0]), h / float(vb[1])
    path = c.beginPath()
    for seg in Path(d):
        if isinstance(seg, Move):
            path.moveTo(seg.end.x * sx, seg.end.y * sy)
        elif isinstance(seg, Line):
            path.lineTo(seg.end.x * sx, seg.end.y * sy)
        elif isinstance(seg, Close):
            path.close()
        elif isinstance(seg, (CubicBezier, QuadraticBezier, Arc)):
            cubics = [seg] if isinstance(seg, CubicBezier) else list(seg.as_cubic_curves()) if isinstance(seg, Arc) else [CubicBezier(seg.start, seg.start + (seg.control - seg.start) * (2 / 3), seg.end + (seg.control - seg.end) * (2 / 3), seg.end)]
            for cb in cubics:
                path.curveTo(cb.control1.x * sx, cb.control1.y * sy, cb.control2.x * sx, cb.control2.y * sy, cb.end.x * sx, cb.end.y * sy)
    return path


def wrap_lines(text: str, font: str, size: float, width: float, spacing: float) -> list[str]:
    def measure(s: str) -> float:
        return pdfmetrics.stringWidth(s, font, size) + spacing * len(s)

    lines: list[str] = []
    for para in text.split("\n"):
        words = para.split(" ")
        line = ""
        for word in words:
            candidate = f"{line} {word}" if line else word
            if not line or measure(candidate) <= width + 1e-6:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def _baseline(center_y: float, font: str, size: float) -> float:
    ascent, descent = pdfmetrics.getAscentDescent(font, size)  # descent is negative
    return center_y + (ascent + descent) / 2


def _draw_string(c: canvas.Canvas, x: float, baseline: float, text: str, font: str, size: float, spacing: float, mode: int = 0) -> None:
    """mode: 0 fill, 1 stroke (outline): PDF text render modes."""
    c.saveState()
    c.translate(x, baseline)
    c.scale(1, -1)
    t = c.beginText(0, 0)
    t.setFont(font, size)
    if mode:
        t.setTextRenderMode(mode)
    if spacing:
        t.setCharSpace(spacing)
    t.textOut(text)
    c.drawText(t)
    c.restoreState()


def _aligned_x(align: str, box_w: float, line_w: float) -> float:
    if align == "center":
        return (box_w - line_w) / 2
    if align == "right":
        return box_w - line_w
    return 0.0


class PDFRenderer:
    def __init__(self, document: dict, assets: dict, options: RenderOptions):
        self.doc = document
        self.assets = assets  # assetId -> DesignAsset
        self.opt = options
        self.storage = private_storage()
        self._image_cache: dict[str, Image.Image] = {}
        spec = document["page"]
        self.W, self.H, self.b = float(spec["widthMm"]), float(spec["heightMm"]), float(spec["bleedMm"])

    # -- images ---------------------------------------------------------------------
    def _load_original(self, asset_id: str) -> Image.Image:
        if asset_id in self._image_cache:
            return self._image_cache[asset_id]
        asset = self.assets.get(asset_id)
        if asset is None:
            raise RenderError(f"Asset {asset_id} not found")
        data = self.storage.read(asset.original_key)
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        img.load()
        self._image_cache[asset_id] = img
        return img

    def _prepare_image(self, el: dict) -> Image.Image:
        src = self._load_original(el["assetId"])
        crop = el["crop"]
        rotate = int(crop.get("rotate", 0))
        if rotate:
            src = src.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}[rotate])
        rw, rh = rotated_size(src.width, src.height, 0)
        rect = compute_crop_rect(rw, rh, el["width"], el["height"], crop)
        box = (round(rect["x"]), round(rect["y"]), round(rect["x"] + rect["width"]), round(rect["y"] + rect["height"]))
        cropped = src.crop(box)
        target_w = max(1, round(el["width"] / 25.4 * self.opt.dpi))
        target_h = max(1, round(el["height"] / 25.4 * self.opt.dpi))
        if cropped.width > target_w * 1.02:
            cropped = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
        alpha = None
        if cropped.mode in ("RGBA", "LA", "P", "PA"):
            rgba = cropped.convert("RGBA")
            a = rgba.split()[-1]
            if self.opt.output_intent != "cmyk" and a.getextrema()[0] < 255:
                # Transparent artwork (logos, cut-outs) keeps its alpha so it sits on coloured panels;
                # CMYK output still flattens to white because the printer profile has no alpha.
                alpha = a
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=a)
            cropped = bg
        elif cropped.mode != "RGB":
            cropped = cropped.convert("RGB")
        cropped = apply_adjust(cropped, el.get("adjust"))
        if el.get("flipX"):
            cropped = cropped.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if el.get("flipY"):
            cropped = cropped.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if alpha is not None:
            if el.get("flipX"):
                alpha = alpha.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if el.get("flipY"):
                alpha = alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            cropped = cropped.convert("RGBA")
            cropped.putalpha(alpha)
        if self.opt.output_intent == "cmyk" and self.opt.icc_profile_path:
            srgb = ImageCms.createProfile("sRGB")
            cropped = ImageCms.profileToProfile(cropped, srgb, self.opt.icc_profile_path, outputMode="CMYK")
        return cropped

    # -- drawing ----------------------------------------------------------------------
    def _page_transform(self, c: canvas.Canvas) -> None:
        # Origin at trim top-left, units = mm, y grows downward.
        c.translate(self.b * MM, (self.H + self.b) * MM)
        c.scale(MM, -MM)

    def _draw_text_block(self, c, el: dict, text: str) -> None:
        font = font_name(el["fontFamily"], el.get("fontWeight", "normal"))
        # Month names, years…: one line, shrunk to the box (same decision as the editor).
        single_line = el.get("binding") in SINGLE_LINE_BINDINGS
        size_pt = (fit_single_line_size(text, el["fontFamily"], el.get("fontWeight", "normal"), el["fontSize"], el.get("letterSpacing", 0), el["width"])
                   if single_line else el["fontSize"])
        size = pt_to_mm(size_pt)
        spacing = pt_to_mm(el.get("letterSpacing", 0))
        lh = size * el.get("lineHeight", 1.2)
        if el.get("backgroundColor"):
            c.setFillColor(_color(el["backgroundColor"]))
            c.rect(0, 0, el["width"], el["height"], stroke=0, fill=1)
        outline = bool(el.get("strokeColor")) and (el.get("strokeWidth") or 0) > 0
        if outline:
            c.setStrokeColor(_color(el["strokeColor"]))
            c.setLineWidth(el["strokeWidth"])
        c.setFillColor(_color(el["color"]))
        lines = [" ".join(text.splitlines())] if single_line else wrap_lines(text, font, size, el["width"], spacing)
        for i, line in enumerate(lines):
            line_w = pdfmetrics.stringWidth(line, font, size) + spacing * len(line)
            x = _aligned_x(el.get("align", "left"), el["width"], line_w)
            baseline = _baseline(i * lh + lh / 2, font, size)
            # Same order as the editor (Konva fillAfterStrokeEnabled): outline first, fill on top.
            if outline:
                _draw_string(c, x, baseline, line, font, size, spacing, mode=1)
            if not (outline and el.get("hollow")):
                _draw_string(c, x, baseline, line, font, size, spacing)

    def _draw_pattern(self, c, el: dict, w: float, h: float) -> None:
        prims = pattern_primitives({**el, "width": w, "height": h})
        c.saveState()
        clip = c.beginPath()
        clip.rect(0, 0, w, h)
        c.clipPath(clip, stroke=0, fill=0)
        for p in prims:
            k = p["kind"]
            if k == "rect":
                c.setFillColor(_color(p["fill"]))
                c.rect(p["x"], p["y"], p["w"], p["h"], stroke=0, fill=1)
            elif k == "circle":
                if p["fill"]:
                    c.setFillColor(_color(p["fill"]))
                if p["stroke"]:
                    c.setStrokeColor(_color(p["stroke"]))
                    c.setLineWidth(p["sw"])
                c.circle(p["cx"], p["cy"], p["r"], stroke=1 if p["stroke"] else 0, fill=1 if p["fill"] else 0)
            elif k == "poly":
                path = c.beginPath()
                pts = p["pts"]
                path.moveTo(pts[0], pts[1])
                for i in range(2, len(pts), 2):
                    path.lineTo(pts[i], pts[i + 1])
                if p["closed"]:
                    path.close()
                if p["fill"]:
                    c.setFillColor(_color(p["fill"]))
                if p["stroke"]:
                    c.setStrokeColor(_color(p["stroke"]))
                    c.setLineWidth(p["sw"])
                c.drawPath(path, stroke=1 if p["stroke"] else 0, fill=1 if p["fill"] else 0)
            elif k == "path":
                vb = el["motif"]["viewBox"]
                c.saveState()
                c.translate(p["x"], p["y"])
                c.setFillColor(_color(p["fill"]))
                c.drawPath(_svg_path(c, p["d"], vb[0] * p["sx"], vb[1] * p["sy"], vb), stroke=0, fill=1, fillMode=0)
                c.restoreState()
        c.restoreState()

    def _draw_primitive(self, c, p: dict) -> None:
        kind = p["kind"]
        if kind == "rect":
            c.setFillColor(_color(p["fill"]))
            c.rect(p["x"], p["y"], p["width"], p["height"], stroke=0, fill=1)
        elif kind == "line":
            c.setStrokeColor(_color(p["stroke"]))
            c.setLineWidth(p["strokeWidth"])
            c.line(p["x1"], p["y1"], p["x2"], p["y2"])
        elif kind == "circle":
            if p.get("fill"):
                c.setFillColor(_color(p["fill"]))
            if p.get("stroke"):
                c.setStrokeColor(_color(p["stroke"]))
                c.setLineWidth(p["strokeWidth"])
            c.circle(p["cx"], p["cy"], p["r"], stroke=1 if p.get("stroke") else 0, fill=1 if p.get("fill") else 0)
        elif kind == "roundRect":
            if p.get("fill"):
                c.setFillColor(_color(p["fill"]))
            if p.get("stroke"):
                c.setStrokeColor(_color(p["stroke"]))
                c.setLineWidth(p["strokeWidth"])
            c.roundRect(p["x"], p["y"], p["width"], p["height"], p["radius"], stroke=1 if p.get("stroke") else 0, fill=1 if p.get("fill") else 0)
        elif kind == "text":
            font = font_name(p["fontFamily"], p["fontWeight"])
            size = pt_to_mm(p["fontSizePt"])
            width = pdfmetrics.stringWidth(p["text"], font, size)
            x = p["x"] + _aligned_x(p["align"], p["width"], width)
            center = p["y"] + p["height"] / 2 if p["vAlign"] == "middle" else p["y"] + size / 2
            c.setFillColor(_color(p["color"]))
            _draw_string(c, x, _baseline(center, font, size), p["text"], font, size, 0)

    def _draw_element(self, c, el: dict, page: dict) -> None:
        if el.get("opacity", 1) <= 0 or el.get("hidden"):
            return
        c.saveState()
        c.translate(el["x"], el["y"])
        if el.get("rotation"):
            c.rotate(el["rotation"])
        c.setFillAlpha(el.get("opacity", 1))
        c.setStrokeAlpha(el.get("opacity", 1))
        t = el["type"]
        w, h = el["width"], el["height"]
        if t == "image":
            if el.get("assetId"):
                img = self._prepare_image(el)
                radius = el.get("cornerRadius", 0)
                mask = el.get("mask") or "rect"
                poly = shape_polygon(mask, w, h)
                if poly:
                    c.clipPath(_polygon_path(c, poly), stroke=0, fill=0)
                elif mask in ("circle", "ellipse"):
                    path = c.beginPath()
                    path.ellipse(0, 0, w, h)
                    c.clipPath(path, stroke=0, fill=0)
                elif radius:
                    path = c.beginPath()
                    path.roundRect(0, 0, w, h, radius)
                    c.clipPath(path, stroke=0, fill=0)
                c.saveState()
                c.translate(0, h)
                c.scale(1, -1)
                c.drawImage(ImageReader(img), 0, 0, w, h, mask="auto" if img.mode == "RGBA" else None)
                c.restoreState()
                if el.get("borderColor") and el.get("borderWidth"):
                    c.setStrokeColor(_color(el["borderColor"]))
                    c.setLineWidth(el["borderWidth"])
                    c.roundRect(0, 0, w, h, radius, stroke=1, fill=0) if radius else c.rect(0, 0, w, h, stroke=1, fill=0)
        elif t == "text":
            text = resolve_text(el, page, self.doc)
            if text.strip():
                self._draw_text_block(c, el, text)
        elif t == "shape":
            if el.get("fill"):
                c.setFillColor(_color(el["fill"]))
            if el.get("stroke"):
                c.setStrokeColor(_color(el["stroke"]))
                c.setLineWidth(el.get("strokeWidth", 0.3))
            fill, stroke = (1 if el.get("fill") else 0), (1 if el.get("stroke") else 0)
            poly = shape_polygon(el["shape"], w, h, el.get("sides") or 6)
            if poly:
                c.drawPath(_polygon_path(c, poly), stroke=stroke, fill=fill)
            elif el["shape"] == "ellipse":
                c.ellipse(0, 0, w, h, stroke=stroke, fill=fill)
            elif el["shape"] == "line":
                c.setStrokeColor(_color(el.get("stroke") or el.get("fill") or "#000000"))
                c.setLineWidth(max(0.1, el.get("strokeWidth") or 0.3))
                c.line(0, h / 2, w, h / 2)
            elif el.get("cornerRadius"):
                c.roundRect(0, 0, w, h, el["cornerRadius"], stroke=stroke, fill=fill)
            else:
                c.rect(0, 0, w, h, stroke=stroke, fill=fill)
        elif t == "graphic":
            if el.get("fill"):
                c.setFillColor(_color(el["fill"]))
            if el.get("stroke"):
                c.setStrokeColor(_color(el["stroke"]))
                c.setLineWidth(el.get("strokeWidth") or 0.3)
            c.drawPath(_svg_path(c, el["path"], w, h, el["viewBox"]), stroke=1 if el.get("stroke") else 0, fill=1 if el.get("fill") else 0, fillMode=0)
        elif t == "pattern":
            self._draw_pattern(c, el, w, h)
        elif t == "calendarGrid":
            cal = self.doc["calendar"]
            ctx = {"year": cal["year"], "weekStart": cal["weekStart"], "locale": cal["locale"], "weekendDays": cal["weekendDays"],
                   "events": self.doc.get("events", []), "holidays": self.opt.holidays,
                   "holidayDisplay": {"showNames": (cal.get("holidays") or {}).get("showNames", True),
                                      "highlight": (cal.get("holidays") or {}).get("highlight", True)}}
            for prim in compute_grid_primitives(el, ctx):
                self._draw_primitive(c, prim)
        c.restoreState()

    def render(self) -> bytes:
        buf = io.BytesIO()
        page_w, page_h = (self.W + 2 * self.b) * MM, (self.H + 2 * self.b) * MM
        c = canvas.Canvas(buf, pagesize=(page_w, page_h), pageCompression=1)
        c.setTitle(self.opt.title or self.doc["meta"].get("title", "Calendar"))
        c.setCreator("Calendar production renderer")
        trim = (self.b * MM, self.b * MM, (self.W + self.b) * MM, (self.H + self.b) * MM)
        for page in self.doc["pages"]:
            c.setTrimBox(trim)
            c.setBleedBox((0, 0, page_w, page_h))
            c.setFillColor(_color(page.get("background") or "#FFFFFF"))
            c.rect(0, 0, page_w, page_h, stroke=0, fill=1)
            c.saveState()
            self._page_transform(c)
            for el in page["elements"]:
                self._draw_element(c, el, page)
            c.restoreState()
            c.showPage()
        c.save()
        return buf.getvalue()


def render_document_pdf(document: dict, assets: dict, options: RenderOptions) -> bytes:
    return PDFRenderer(document, assets, options).render()
