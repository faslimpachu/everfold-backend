"""
Creative Design Studio services (staff only): free-form designs of any category and size,
print/preview export, publishing as versioned templates, and external design import.
"""
from __future__ import annotations

import io
import json
import uuid
import zipfile
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.catalog.models import ProductVariant
from apps.design_templates.models import Template, TemplateCategory
from apps.design_templates.services import publish_version
from common.exceptions import DomainError
from common.storage import private_storage

from .models import Design, DesignAsset
from .validation import referenced_asset_ids, validate_document

PACKAGE_FORMAT_VERSION = 1
MAX_PACKAGE_BYTES = 60 * 1024 * 1024


def page_spec(width_mm: float, height_mm: float, bleed: float = 3, safe: float = 5, dpi: int = 300) -> dict:
    if not (20 <= width_mm <= 1200 and 20 <= height_mm <= 1200):
        raise DomainError("Size must be between 20 mm and 1200 mm.", code="invalid_size")
    return {"widthMm": round(width_mm, 2), "heightMm": round(height_mm, 2), "bleedMm": bleed, "safeMm": safe, "dpi": dpi,
            "orientation": "landscape" if width_mm > height_mm else "portrait"}


def create_studio_design(*, user, document: dict, category: str, title: str, variant: ProductVariant | None = None) -> Design:
    """Document is built by the studio client (blank/template/layout); the server validates it."""
    if variant is not None:
        spec = variant.page_spec()
        page = document.get("page") or {}
        if abs(page.get("widthMm", 0) - spec["widthMm"]) > 0.5 or abs(page.get("heightMm", 0) - spec["heightMm"]) > 0.5:
            raise DomainError("Canvas size must match the selected product size.", code="format_mismatch")
        document["page"] = spec
        document["product"] = {"productId": variant.product_id, "variantId": variant.pk, "formatCode": variant.format_code}
    document["category"] = category
    document.setdefault("meta", {})["title"] = title[:120]
    validate_document(document)
    return Design.objects.create(
        user=user, kind="studio", category=category, title=title[:120] or "Untitled design", document=document,
        product=variant.product if variant else None, variant=variant,
    )


def export_pdf(design: Design) -> tuple[str, dict]:
    """Render the design with the PRODUCTION renderer; returns (signed URL, preflight report)."""
    from apps.fulfillment.renderer.pdf import RenderError, RenderOptions, render_document_pdf
    from apps.fulfillment.renderer.preflight import run_preflight
    from apps.fulfillment.services import holidays_for

    doc = design.document
    assets = {str(a.public_id): a for a in DesignAsset.objects.filter(public_id__in=referenced_asset_ids(doc))}
    report = run_preflight(doc, assets)
    blocking = [e for e in report["errors"] if e["code"] in ("missing_font", "missing_image", "invalid_page_size", "complex_script")]
    if blocking:
        raise DomainError("This design can't be exported yet.", code="preflight_failed", extra={"details": [e["message"] for e in blocking[:10]]})
    try:
        pdf = render_document_pdf(doc, assets, RenderOptions(dpi=int(doc["page"].get("dpi", 300)), title=design.title, holidays=holidays_for(doc)))
    except (RenderError, OSError, ValueError) as exc:
        raise DomainError(f"Export failed: {exc}", code="render_failed") from exc
    key = f"studio-exports/{design.public_id}/{timezone.now():%Y%m%d%H%M%S}.pdf"
    private_storage().save(key, pdf, "application/pdf")
    return private_storage().signed_url(key, download_name=f"{slugify(design.title) or 'design'}.pdf"), report


@transaction.atomic
def publish_as_template(design: Design, user, *, template_id: int | None, name: str, category_slug: str, product_ids: list[int],
                        notes: str = "", make_current: bool = True):
    """Publish a studio design as a NEW template or a new VERSION of an existing one."""
    doc = design.document
    format_code = (doc.get("product") or {}).get("formatCode") or "CUSTOM"
    if format_code == "CUSTOM":
        format_code = f"CUSTOM-{round(doc['page']['widthMm'])}x{round(doc['page']['heightMm'])}"
        doc["product"]["formatCode"] = format_code
    if template_id:
        template = Template.objects.select_for_update().get(pk=template_id)
    else:
        category, _ = TemplateCategory.objects.get_or_create(slug=slugify(category_slug or "general")[:80] or "general",
                                                             defaults={"name": (category_slug or "General").title()})
        base = slugify(name)[:100] or "template"
        slug = base
        while Template.objects.filter(slug=slug).exists():
            slug = f"{base}-{uuid.uuid4().hex[:5]}"
        template = Template.objects.create(name=name[:120] or design.title, slug=slug, category=category, format_code=format_code,
                                           design_category=design.category, created_by=user, is_active=False)
        if product_ids:
            template.products.set(product_ids)
    if template.format_code != format_code:
        raise DomainError(f"This template is for {template.format_code}; the design is {format_code}.", code="format_mismatch")
    version = publish_version(template, doc, user=user, notes=notes, make_current=make_current)
    return template, version


def _ingest_bytes(data: bytes, filename: str, user) -> DesignAsset:
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .assets import ingest_upload

    return ingest_upload(SimpleUploadedFile(filename, data), user=user, guest_key=None, rights_confirmed=True)


# ── Import: raster normalisation ─────────────────────────────────────────────────────────────────────
RASTER_EXTS = (".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".webp", ".gif", ".bmp", ".dib", ".tif", ".tiff", ".psd", ".tga",
               ".ico", ".jp2", ".j2k", ".jpx", ".ppm", ".pgm", ".pbm", ".pnm", ".pcx", ".dds", ".sgi", ".rgb", ".heic", ".heif", ".avif")
PDF_EXTS = (".pdf", ".ai")
MAX_IMPORT_PAGES = 24
IMPORT_DPI = 300
SVG_MAX_ELEMENTS = 200  # schema: max 200 elements per page
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"


def _normalize_raster(data: bytes, filename: str) -> tuple[bytes, str]:
    """Turn any image Pillow can read into PNG (keeps transparency) or JPEG the asset pipeline accepts.

    Upscales tiny artwork to the print minimum and downscales anything over the pixel cap."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        ext = filename.rsplit(".", 1)[-1].upper() if "." in filename else "this"
        raise DomainError(f"Couldn't read the {ext} file. Re-save it as PNG, JPG or SVG and try again.", code="unreadable_image") from exc
    fmt = img.format
    if getattr(img, "n_frames", 1) > 1:
        img.seek(0)
    img = ImageOps.exif_transpose(img)
    w, h = img.size
    minimum = settings.UPLOAD_MIN_DIMENSION
    factor = 1.0
    if min(w, h) < minimum:
        factor = minimum / min(w, h)
    max_px = settings.UPLOAD_MAX_PIXELS
    if w * h * factor * factor > max_px:
        factor = (max_px / (w * h)) ** 0.5 * 0.99
    if fmt in ("JPEG", "PNG", "WEBP") and factor == 1.0 and len(data) <= settings.UPLOAD_MAX_BYTES:
        return data, filename
    if factor != 1.0:
        img = img.resize((max(1, round(w * factor)), max(1, round(h * factor))), Image.LANCZOS)
    has_alpha = img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)
    stem = filename.rsplit(".", 1)[0] or "artwork"
    out = io.BytesIO()
    if has_alpha:
        img.convert("RGBA").save(out, "PNG", optimize=True)
        name = f"{stem}.png"
    else:
        img.convert("RGB").save(out, "JPEG", quality=94, subsampling=0)
        name = f"{stem}.jpg"
    return out.getvalue(), name


def _pdf_pages_to_images(data: bytes, page: dict) -> list[tuple[bytes, str]]:
    """Rasterise PDF / Illustrator (PDF-compatible) pages at print resolution."""
    import pypdfium2 as pdfium

    if not data.lstrip()[:5].startswith(b"%PDF"):
        raise DomainError("This Illustrator file wasn't saved with PDF compatibility. Re-save it with “Create PDF Compatible File” "
                          "ticked, or export it as SVG.", code="unsupported_ai")
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise DomainError("Couldn't open this PDF (it may be encrypted or damaged).", code="invalid_pdf") from exc
    out = []
    target_w_px = (page["widthMm"] + 2 * page["bleedMm"]) / 25.4 * IMPORT_DPI
    for i in range(min(len(pdf), MAX_IMPORT_PAGES)):
        pg = pdf[i]
        pw, ph = pg.get_size()  # points
        scale = max(0.5, min(target_w_px / max(pw, 1), 8.0))
        if pw * ph * scale * scale > settings.UPLOAD_MAX_PIXELS:
            scale = (settings.UPLOAD_MAX_PIXELS / (pw * ph)) ** 0.5 * 0.98
        bmp = pg.render(scale=scale, fill_color=(255, 255, 255, 255))
        buf = io.BytesIO()
        bmp.to_pil().convert("RGB").save(buf, "JPEG", quality=93)
        out.append(_normalize_raster(buf.getvalue(), f"page-{i + 1}.jpg"))
    if not out:
        raise DomainError("This PDF has no pages.", code="invalid_pdf")
    return out


def _image_page(asset_public_id: str, page: dict, *, locked: bool = True) -> dict:
    b = page["bleedMm"]
    img = {"id": f"imp_{uuid.uuid4().hex[:12]}", "type": "image", "name": "user:imported-artwork", "x": -b, "y": -b,
           "width": page["widthMm"] + 2 * b, "height": page["heightMm"] + 2 * b, "rotation": 0, "opacity": 1, "locked": locked,
           "assetId": asset_public_id, "crop": {"zoom": 1, "panX": 0.5, "panY": 0.5, "rotate": 0}, "placeholder": False,
           "cornerRadius": 0, "borderColor": None, "borderWidth": 0}
    return {"id": f"page_{uuid.uuid4().hex[:10]}", "kind": "page", "month": None, "background": "#FFFFFF", "layoutId": None, "elements": [img]}


# ── Import: editable SVG ─────────────────────────────────────────────────────────────────────────────
def _compact_d(path, decimals: int = 1, tolerance: float = 0.0) -> str:
    """Serialise a path compactly; with a tolerance, drop line points closer than that to the last kept point."""
    from svgelements import Close, CubicBezier, Line, Move, QuadraticBezier

    def n(v: float) -> str:
        r = round(v, decimals)
        s = f"{r:.{decimals}f}".rstrip("0").rstrip(".") if decimals else str(int(r))
        return "0" if s in ("-0", "") else s

    def pt(p) -> str:
        return f"{n(p.x)},{n(p.y)}"

    out: list[str] = []
    last = None
    segs = list(path)
    for i, seg in enumerate(segs):
        if isinstance(seg, Move):
            out.append("M" + pt(seg.end))
            last = seg.end
        elif isinstance(seg, Close):
            out.append("Z")
            last = None
        elif isinstance(seg, Line):
            nxt = segs[i + 1] if i + 1 < len(segs) else None
            if tolerance and last is not None and isinstance(nxt, Line) and abs(seg.end - last) < tolerance:
                continue
            out.append("L" + pt(seg.end))
            last = seg.end
        elif isinstance(seg, CubicBezier):
            out.append(f"C{pt(seg.control1)} {pt(seg.control2)} {pt(seg.end)}")
            last = seg.end
        elif isinstance(seg, QuadraticBezier):
            out.append(f"Q{pt(seg.control)} {pt(seg.end)}")
            last = seg.end
    return "".join(out)


def _reject_unsafe_xml(svg_bytes: bytes) -> None:
    """SVGs never need a DOCTYPE or entity declarations; refusing them blocks entity-expansion and external-entity attacks."""
    head = svg_bytes[:65536].lower()
    if b"<!doctype" in head or b"<!entity" in head or b"<!entity" in svg_bytes.lower():
        raise DomainError("This SVG contains a DOCTYPE or entity declaration. Export it again as plain SVG.", code="invalid_svg")


def _prepare_svg(svg_bytes: bytes):
    """Parse with ElementTree to (a) collapse <tspan>s into their <text> and (b) collect gradient fallback colours."""
    import re
    import xml.etree.ElementTree as ET

    _reject_unsafe_xml(svg_bytes)
    try:
        root = ET.fromstring(svg_bytes)  # noqa: S314 - DOCTYPE/ENTITY refused above; staff-only upload
    except ET.ParseError as exc:
        raise DomainError("This SVG file is not valid XML.", code="invalid_svg") from exc
    stops: dict[str, str] = {}
    by_id = {el.get("id"): el for el in root.iter() if el.get("id")}

    def stop_color(grad, depth=0):
        found = []
        for st in grad.iter(f"{{{SVG_NS}}}stop"):
            col = st.get("stop-color")
            m = re.search(r"stop-color\s*:\s*([^;]+)", st.get("style") or "")
            if m:
                col = m.group(1).strip()
            if col:
                found.append(col)
        if not found and depth < 4:
            href = grad.get("href") or grad.get(f"{{{XLINK_NS}}}href") or ""
            if href.startswith("#") and href[1:] in by_id:
                return stop_color(by_id[href[1:]], depth + 1)
        return found[len(found) // 2] if found else None

    for tag in ("linearGradient", "radialGradient"):
        for g in root.iter(f"{{{SVG_NS}}}{tag}"):
            if g.get("id"):
                c = stop_color(g)
                if c:
                    stops[g.get("id")] = c

    for txt in list(root.iter(f"{{{SVG_NS}}}text")):
        children = list(txt)
        if not children:
            continue
        lines: list[str] = []
        cur = (txt.text or "").strip()
        first = None
        for ch in children:
            if ch.tag != f"{{{SVG_NS}}}tspan":
                continue
            content = " ".join("".join(ch.itertext()).split())
            new_line = (ch.get("y") is not None or ch.get("dy") not in (None, "0")) and (cur or lines)
            if first is None:
                first = ch
            if new_line:
                lines.append(cur)
                cur = content
            else:
                cur = f"{cur} {content}".strip() if cur and content else (cur or content)
            if (ch.tail or "").strip():
                cur = f"{cur} {ch.tail.strip()}".strip()
        lines.append(cur)
        if first is not None:
            # Only inherit a tspan's styling when the <text> has no text of its own (styling lives on the tspan).
            attrs = ("x", "y") if (txt.text or "").strip() else ("x", "y", "font-family", "font-size", "font-weight", "fill", "text-anchor", "style")
            for attr in attrs:
                if txt.get(attr) is None and first.get(attr) is not None:
                    val = first.get(attr)
                    txt.set(attr, val.split()[0] if attr in ("x", "y") else val)
        for ch in children:
            txt.remove(ch)
        txt.text = "\n".join(l for l in lines if l is not None)
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", XLINK_NS)
    has_viewport = bool(root.get("viewBox") or (root.get("width") and root.get("height")))
    return ET.tostring(root), stops, has_viewport


def _hex(color, fallback=None) -> tuple[str | None, float]:
    if color is None or getattr(color, "value", None) is None:
        return fallback, 1.0
    return color.hexrgb.upper(), (color.alpha / 255.0 if color.alpha is not None else 1.0)


def _svg_to_elements(svg_bytes: bytes, page: dict, *, user=None) -> list[dict]:
    """Convert an SVG into separately editable layers: every shape becomes a vector graphic in its own box,
    <text> becomes live text, embedded images become image layers. All layers share one group so the
    artwork moves as one piece; click again to edit a single part."""
    import base64

    _reject_unsafe_xml(svg_bytes)
    import math

    from svgelements import SVG, Color, Image as SvgImage, Matrix, Path, Shape, Text

    from common.fonts import allowed_families
    from apps.fulfillment.renderer.text_layout import measure_text

    cleaned, gradient_stops, has_viewport = _prepare_svg(svg_bytes)
    try:
        svg = SVG.parse(io.BytesIO(cleaned), reify=True)
    except Exception as exc:  # svgelements raises assorted errors on malformed input
        raise DomainError("Couldn't read this SVG file.", code="invalid_svg") from exc

    shapes = []
    for el in svg.elements():
        if isinstance(el, (Shape, Text, SvgImage)):
            if (el.values.get("visibility") in ("hidden", "collapse")) or el.values.get("display") == "none":
                continue
            shapes.append(el)
    if len(shapes) > SVG_MAX_ELEMENTS:
        raise DomainError(f"This SVG has too many parts to keep editable (over {SVG_MAX_ELEMENTS}).", code="svg_too_complex")

    # Artwork canvas: the SVG's own viewport, else the bounding box of everything.
    W = float(svg.width or 0) if svg.width else 0.0
    H = float(svg.height or 0) if svg.height else 0.0
    if not has_viewport or not W or not H or W <= 1 or H <= 1:
        boxes = [s.bbox() for s in shapes if isinstance(s, Shape) and s.bbox()]
        if not boxes:
            raise DomainError("No importable artwork was found in this SVG.", code="empty_svg")
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        W, H = max(b[2] for b in boxes) - x0, max(b[3] for b in boxes) - y0
        origin = (x0, y0)
    else:
        origin = (0.0, 0.0)
    scale = min(page["widthMm"] / W, page["heightMm"] / H)  # mm per svg px
    ox = (page["widthMm"] - W * scale) / 2 - origin[0] * scale
    oy = (page["heightMm"] - H * scale) / 2 - origin[1] * scale
    families = {f.lower(): f for f in allowed_families()}
    fallback_family = "Manrope" if "manrope" in families else (next(iter(families.values())) if families else "Inter")
    group = f"grp_imp_{uuid.uuid4().hex[:10]}"
    out: list[dict] = []
    locals_: dict[str, object] = {}  # graphic id -> normalised Path, for re-simplifying to fit the size budget
    pending_images: list[tuple[dict, bytes, str]] = []  # ingested only once the import is known to fit
    skipped = 0

    def to_mm(x, y):
        return ox + x * scale, oy + y * scale

    def paint(el, attr):
        raw = (el.values.get(attr) or "").strip()
        if raw.startswith("url("):
            ref = raw[4:].split(")")[0].strip().strip("'\"").lstrip("#")
            col = gradient_stops.get(ref)
            if not col:
                return ("#9A9A9A", 1.0) if attr == "fill" else (None, 1.0)
            try:
                return _hex(Color(col))
            except Exception:  # noqa: BLE001 - any unparseable colour falls back to grey
                return "#9A9A9A", 1.0
        return _hex(getattr(el, attr))

    def add_graphic(d: str, bbox, fill, stroke, sw_mm, opacity, label):
        bx0, by0, bx1, by1 = bbox
        pad = sw_mm / 2 / scale if stroke else 0  # svg px
        bx0, by0, bx1, by1 = bx0 - pad, by0 - pad, bx1 + pad, by1 + pad
        bw, bh = max(bx1 - bx0, 1e-6), max(by1 - by0, 1e-6)
        k = 1000.0 / max(bw, bh)
        vb = [max(1.0, round(bw * k, 2)), max(1.0, round(bh * k, 2))]
        local = Path(d) * Matrix(f"translate({-bx0},{-by0})") * Matrix(f"scale({k})")
        local.reify()
        local.approximate_arcs_with_cubics()
        path = _compact_d(local, 1)
        for decimals, tol in ((0, 0.0), (0, 1.0), (0, 2.0), (0, 4.0), (0, 8.0), (0, 16.0)):
            if len(path) <= 20000:
                break
            path = _compact_d(local, decimals, tol)  # simplify very detailed artwork until it fits one layer
        if len(path) > 20000:
            return False
        x, y = to_mm(bx0, by0)
        # Width/height follow the viewBox ratio so the stroke & path are scaled uniformly.
        width_mm, height_mm = max(0.5, vb[0] / k * scale), max(0.5, vb[1] / k * scale)
        el_id = f"imp_{uuid.uuid4().hex[:12]}"
        locals_[el_id] = local
        out.append({
            "id": el_id, "type": "graphic", "name": label[:80], "x": round(x, 3), "y": round(y, 3),
            "width": round(width_mm, 3), "height": round(height_mm, 3), "rotation": 0, "opacity": round(max(0.0, min(1.0, opacity)), 3),
            "locked": False, "groupId": group, "path": path, "viewBox": vb, "fill": fill, "stroke": stroke,
            "strokeWidth": round(min(50.0, sw_mm), 3) if stroke else 0, "assetKey": None,
        })
        return True

    for el in shapes:
        if len(out) >= SVG_MAX_ELEMENTS:
            raise DomainError(f"This SVG has too many parts to keep editable (over {SVG_MAX_ELEMENTS}).", code="svg_too_complex")
        label = f"user:{el.id or type(el).__name__.lower()}"
        base_opacity = float(el.values.get("opacity", 1) or 1)

        if isinstance(el, Text):
            text = (el.text or "").strip()
            if not text:
                continue
            m = el.transform
            det = abs(m.a * m.d - m.b * m.c) or 1.0
            size_px = float(el.font_size or 16) * math.sqrt(det)
            size_mm = size_px * scale
            size_pt = max(4.0, min(400.0, size_mm / (25.4 / 72)))
            raw_family = (el.font_family or "").split(",")[0].strip().strip("'\"")
            family = families.get(raw_family.lower(), fallback_family)
            weight_raw = str(el.font_weight or "normal").lower()
            weight = "bold" if weight_raw in ("bold", "bolder") or (weight_raw.isdigit() and int(weight_raw) >= 600) else "normal"
            color, alpha = _hex(el.fill, "#000000")
            lines = text.split("\n")
            width_mm = max(measure_text(ln, family, size_pt, weight) for ln in lines) * 1.08 + 1
            px, py = m.point_in_matrix_space((float(el.x or 0), float(el.y or 0)))
            bx, by = to_mm(px, py)
            anchor = (el.anchor or "start").lower()
            align = {"middle": "center", "end": "right"}.get(anchor, "left")
            left = bx - (width_mm / 2 if align == "center" else width_mm if align == "right" else 0)
            out.append({
                "id": f"imp_{uuid.uuid4().hex[:12]}", "type": "text", "name": label[:80],
                "x": round(left, 3), "y": round(by - size_mm * 0.9, 3), "width": round(max(0.5, width_mm), 3),
                "height": round(max(0.5, size_mm * 1.25 * len(lines)), 3), "rotation": round(math.degrees(math.atan2(m.b, m.a)), 2),
                "opacity": round(max(0.0, min(1.0, base_opacity * alpha)), 3), "locked": False, "groupId": group,
                "text": text[:1000], "binding": None, "role": "custom", "fontFamily": family, "fontWeight": weight,
                "fontSize": round(size_pt, 2), "color": color or "#000000", "align": align, "lineHeight": 1.2,
                "letterSpacing": 0, "uppercase": False,
            })
            continue

        if isinstance(el, SvgImage):
            url = el.url or ""
            if not url.startswith("data:image/") or ";base64," not in url or user is None:
                skipped += 1
                continue
            try:
                blob = base64.b64decode(url.split(";base64,", 1)[1])
                data, fname = _normalize_raster(blob, "embedded." + url[11:url.index(";")].split("+")[0])
            except (DomainError, ValueError):
                skipped += 1
                continue
            m = el.transform
            corners = [m.point_in_matrix_space((float(el.x or 0) + dx, float(el.y or 0) + dy))
                       for dx in (0, float(el.width or 0)) for dy in (0, float(el.height or 0))]
            xs, ys = [c[0] for c in corners], [c[1] for c in corners]
            x, y = to_mm(min(xs), min(ys))
            image_el = {
                "id": f"imp_{uuid.uuid4().hex[:12]}", "type": "image", "name": label[:80], "x": round(x, 3), "y": round(y, 3),
                "width": round(max(0.5, (max(xs) - min(xs)) * scale), 3), "height": round(max(0.5, (max(ys) - min(ys)) * scale), 3),
                "rotation": 0, "opacity": round(max(0.0, min(1.0, base_opacity)), 3), "locked": False, "groupId": group,
                "assetId": None, "crop": {"zoom": 1, "panX": 0.5, "panY": 0.5, "rotate": 0}, "placeholder": False,
                "cornerRadius": 0, "borderColor": None, "borderWidth": 0,
            }
            out.append(image_el)
            pending_images.append((image_el, data, fname))
            continue

        # Vector shape
        try:
            path = Path(el)
            path.reify()
        except Exception:  # noqa: BLE001 - a shape svgelements cannot convert is skipped and counted
            skipped += 1
            continue
        if not len(path):
            continue
        fill, fill_a = paint(el, "fill")
        if type(el).__name__ in ("SimpleLine", "Line"):
            fill = None  # a line has no area; SVG's default black fill would be meaningless
        stroke, stroke_a = paint(el, "stroke")
        sw_px = float(el.stroke_width or 0) if stroke else 0.0
        if stroke and sw_px <= 0:
            stroke = None
        if not fill and not stroke:
            continue
        opacity = base_opacity * (fill_a if fill else stroke_a)
        sw_mm = sw_px * scale
        bbox = path.bbox()
        if not bbox:
            continue
        d = path.d()
        if add_graphic(d, bbox, fill, stroke, sw_mm, opacity, label):
            continue
        # Too detailed for one layer: split into sub-paths, packing as many as fit per layer.
        chunk: list[str] = []
        size = 0
        for sub in path.as_subpaths():
            sd = Path(sub).d()
            if not sd:
                continue
            if chunk and size + len(sd) > 15000:
                cd = " ".join(chunk)
                if not add_graphic(cd, Path(cd).bbox(), fill, stroke, sw_mm, opacity, label):
                    skipped += 1
                chunk, size = [], 0
            chunk.append(sd)
            size += len(sd) + 1
        if chunk:
            cd = " ".join(p.d() for p in chunk)
            if not add_graphic(cd, Path(cd).bbox(), fill, stroke, sw_mm, opacity, label):
                skipped += 1

    if not out:
        raise DomainError("No importable shapes or text were found in this SVG.", code="empty_svg")

    # Keep the whole design under the document size limit: simplify every vector layer a little more each round.
    from .validation import MAX_DOCUMENT_BYTES

    budget = MAX_DOCUMENT_BYTES - 60_000  # room for the rest of the document
    for tol in (1.0, 2.0, 4.0, 8.0, 16.0, 32.0):
        if len(json.dumps(out)) <= budget:
            break
        for el in out:
            if el["type"] == "graphic":
                simpler = _compact_d(locals_[el["id"]], 0, tol)
                if len(simpler) < len(el["path"]):
                    el["path"] = simpler
    if len(json.dumps(out)) > budget:
        raise DomainError("This SVG is too detailed to keep every shape editable.", code="svg_too_complex")

    for image_el, data, fname in pending_images:
        image_el["assetId"] = str(_ingest_bytes(data, fname, user).public_id)
    if len(out) == 1:
        out[0]["groupId"] = None
    return out


def import_design(upload, *, user, category: str, title: str, page: dict) -> Design:
    """
    Import an external design.
      * .zip: template package (see TEMPLATE_FORMAT_SPECIFICATION.md): manifest.json + document.json + assets/
      * .svg: fully editable: shapes become vector layers, <text> becomes live text, embedded images become photo layers
      * .pdf / .ai. Every page (up to 24) is rendered at print resolution into its own design page
      * images (png, jpg, webp, gif, bmp, tiff, psd, tga, ico, jp2 …), placed as a full-bleed background layer
    """
    name = (getattr(upload, "name", "") or "").lower()
    data = upload.read()
    if len(data) > MAX_PACKAGE_BYTES:
        raise DomainError("File is too large (max 60 MB).", code="file_too_large")
    if not data:
        raise DomainError("The file is empty.", code="empty_file")
    base = {"schemaVersion": 1, "editorVersion": "1.0.0", "product": {"productId": None, "variantId": None, "formatCode": "CUSTOM"},
            "template": None, "page": page,
            "theme": {"background": "#FFFFFF", "text": "#2A211B", "primary": "#2A211B", "accent": "#8C5A2B", "muted": "#7D7368",
                      "headingFont": "Instrument Serif", "bodyFont": "Manrope"},
            "calendar": {"year": settings.CALENDAR_YEAR, "weekStart": 1, "locale": "en", "dateFormat": "D MMM YYYY", "weekendDays": [0], "holidaySetId": None},
            "events": [], "pages": [], "meta": {"title": title, "familyName": "", "updatedAt": None}, "category": category}

    if name.endswith(".zip"):
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
            manifest = json.loads(zf.read("manifest.json"))
            document = json.loads(zf.read(manifest.get("document", "document.json")))
        except (zipfile.BadZipFile, KeyError, ValueError) as exc:
            raise DomainError("Invalid package: manifest.json and document.json are required.", code="invalid_package") from exc
        if int(manifest.get("formatVersion", 0)) != PACKAGE_FORMAT_VERSION:
            raise DomainError(f"Unsupported package version (expected {PACKAGE_FORMAT_VERSION}).", code="invalid_package")
        mapping: dict[str, str] = {}
        for ref, path in (manifest.get("assets") or {}).items():
            if not path.startswith("assets/") or ".." in path:
                raise DomainError("Invalid asset path in package.", code="invalid_package")
            asset = _ingest_bytes(zf.read(path), path.rsplit("/", 1)[-1], user)
            mapping[ref] = str(asset.public_id)
        for pg in document.get("pages", []):
            for el in pg.get("elements", []):
                if el.get("type") == "image" and el.get("assetId"):
                    el["assetId"] = mapping.get(el["assetId"], None)
        document["product"] = {"productId": None, "variantId": None, "formatCode": document.get("product", {}).get("formatCode", "CUSTOM")}
        document["template"] = None
        return create_studio_design(user=user, document=document, category=manifest.get("category", category), title=manifest.get("name", title))

    looks_svg = name.endswith((".svg", ".svgz")) or (b"<svg" in data[:2048] and not name.endswith(PDF_EXTS))
    if looks_svg:
        if name.endswith(".svgz") or data[:2] == b"\x1f\x8b":
            import gzip
            try:
                data = gzip.decompress(data)
            except OSError as exc:
                raise DomainError("Couldn't decompress this SVGZ file.", code="invalid_svg") from exc
        elements = _svg_to_elements(data, page, user=user)
        base["pages"] = [{"id": f"page_{uuid.uuid4().hex[:10]}", "kind": "page", "month": None, "background": "#FFFFFF", "layoutId": None, "elements": elements}]
        return create_studio_design(user=user, document=base, category=category, title=title)

    if name.endswith(PDF_EXTS) or data[:5] == b"%PDF-":
        pages = []
        for blob, fname in _pdf_pages_to_images(data, page):
            asset = _ingest_bytes(blob, fname, user)
            pages.append(_image_page(str(asset.public_id), page))
        base["pages"] = pages
        return create_studio_design(user=user, document=base, category=category, title=title)

    if name.endswith((".eps", ".ps")):
        raise DomainError("EPS files can't be read on the server. Export the artwork as SVG (to keep it editable), PDF or PNG.", code="unsupported_eps")
    if name.endswith((".cdr", ".indd", ".sketch", ".fig", ".xd", ".afdesign")):
        raise DomainError("Export this design as SVG (editable), PDF or PNG from your design app, then import it here.", code="unsupported_file")

    # Anything else: try it as an image (covers every raster format Pillow understands).
    blob, fname = _normalize_raster(data, name or "artwork.png")
    asset = _ingest_bytes(blob, fname, user)
    base["pages"] = [_image_page(str(asset.public_id), page)]
    return create_studio_design(user=user, document=base, category=category, title=title)


def export_package(design: Design) -> bytes:
    """Export a studio design as a portable template package (same format as import)."""
    storage = private_storage()
    buf = io.BytesIO()
    doc = json.loads(json.dumps(design.document))
    assets = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for asset in DesignAsset.objects.filter(public_id__in=referenced_asset_ids(doc)):
            path = f"assets/{asset.public_id}.{asset.original_key.rsplit('.', 1)[-1]}"
            zf.writestr(path, storage.read(asset.original_key))
            assets[str(asset.public_id)] = path
        zf.writestr("document.json", json.dumps(doc, indent=1))
        zf.writestr("manifest.json", json.dumps({"formatVersion": PACKAGE_FORMAT_VERSION, "name": design.title, "category": design.category,
                                                  "document": "document.json", "assets": assets,
                                                  "exportedAt": (timezone.now() + timedelta(0)).isoformat()}, indent=1))
    return buf.getvalue()
