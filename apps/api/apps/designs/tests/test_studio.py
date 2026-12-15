import copy
import io
import uuid

import pytest

from apps.accounts.models import User
from apps.design_templates.models import Template
from apps.designs.models import Design
from apps.fulfillment.renderer.pdf import RenderOptions, render_document_pdf
from common.storage import private_storage

pytestmark = pytest.mark.django_db

STAR = "M50 4 L61 38 L97 38 L68 59 L79 94 L50 73 L21 94 L32 59 L3 38 L39 38 Z"
RING = "M50 2 A48 48 0 1 1 49.99 2 Z M50 10 A40 40 0 1 0 50.01 10 Z"


def base_el(**kw):
    return {"id": f"e_{uuid.uuid4().hex[:8]}", "x": 20, "y": 20, "width": 60, "height": 60, "rotation": 0, "opacity": 1, "locked": False, "name": "user:x", **kw}


def poster_doc(asset_id=None):
    img = base_el(type="image", assetId=asset_id, crop={"zoom": 1.2, "panX": 0.3, "panY": 0.5, "rotate": 90}, placeholder=True, cornerRadius=0,
                  borderColor=None, borderWidth=0, mask="arch", flipX=True, adjust={"brightness": 0.1, "contrast": 0.1, "saturation": -0.5, "sepia": True})
    return {
        "schemaVersion": 1, "editorVersion": "1.0.0", "product": {"productId": None, "variantId": None, "formatCode": "CUSTOM"}, "template": None,
        "page": {"widthMm": 210, "heightMm": 297, "bleedMm": 3, "safeMm": 5, "dpi": 300, "orientation": "portrait"},
        "theme": {"background": "#F7F3EC", "text": "#2A211B", "primary": "#2A211B", "accent": "#8C5A2B", "muted": "#7D7368",
                  "headingFont": "Instrument Serif", "bodyFont": "Manrope"},
        "calendar": {"year": 2027, "weekStart": 1, "locale": "en", "dateFormat": "D MMM YYYY", "weekendDays": [0], "holidaySetId": None},
        "events": [], "meta": {"title": "Poster", "familyName": "", "updatedAt": None}, "category": "poster",
        "pages": [{"id": "p1", "kind": "page", "month": None, "background": "#F7F3EC", "layoutId": None, "elements": [
            img,
            base_el(type="graphic", path=STAR, viewBox=[100, 100], fill="#8C5A2B", stroke=None, strokeWidth=0, assetKey="star", groupId="g1"),
            base_el(type="graphic", path=RING, viewBox=[100, 100], fill="#2A211B", stroke=None, strokeWidth=0, assetKey="circle-ring", groupId="g1", x=90),
            base_el(type="shape", shape="star", sides=5, fill="#C9A86A", stroke="#2A211B", strokeWidth=0.3, cornerRadius=0, y=120),
            base_el(type="shape", shape="arrow", fill="#2A211B", stroke=None, strokeWidth=0, cornerRadius=0, y=190, height=20),
            base_el(type="text", text="Hidden layer", binding=None, role="custom", fontFamily="Great Vibes", fontWeight="normal", fontSize=40,
                    color="#2A211B", align="center", lineHeight=1.1, letterSpacing=0, uppercase=False, hidden=True, y=230, width=170, height=30),
            base_el(type="text", text="Studio poster", binding=None, role="title", fontFamily="Cormorant Garamond", fontWeight="bold", fontSize=48,
                    color="#2A211B", align="left", lineHeight=1.1, letterSpacing=0, uppercase=False, x=20, y=250, width=170, height=30),
        ]}],
    }


@pytest.fixture
def designer(client):
    User.objects.create(phone="+919812300001", is_staff=True, staff_role="content_manager")
    client.login("9812300001")
    return client


def upload(c, jpeg):
    return c.post("/api/v1/assets/", {"file": jpeg(2400, 1800), "rights_confirmed": "true"}, multipart=True).json()["id"]


def test_studio_design_lifecycle(designer, jpeg):
    asset = upload(designer, jpeg)
    r = designer.post("/api/v1/admin/studio/designs/", {"category": "poster", "title": "Monsoon poster", "document": poster_doc(asset)})
    assert r.status_code == 201, r.content
    d = r.json()
    assert d["kind"] == "studio" and d["product"] is None

    # Autosave through the normal design API works for product-less designs
    doc = d["document"]
    doc["pages"][0]["elements"][3]["sides"] = 7
    s = designer.put(f"/api/v1/designs/{d['id']}/", {"document": doc, "base_revision": d["revision"]})
    assert s.status_code == 200, s.content

    exp = designer.post(f"/api/v1/admin/studio/designs/{d['id']}/export-pdf/")
    assert exp.status_code == 200, exp.content
    pdf = designer.get(exp.json()["url"]).content
    assert pdf.startswith(b"%PDF")

    pub = designer.post(f"/api/v1/admin/studio/designs/{d['id']}/publish/", {"name": "Monsoon Poster", "category": "poster", "notes": "v1"})
    assert pub.status_code == 201, pub.content
    t = Template.objects.get(pk=pub.json()["template_id"])
    assert t.format_code == "CUSTOM-210x297" and t.current_version.version == 1 and not t.is_active  # draft until published
    # Templates never carry the designer's photos
    imgs = [e for e in t.current_version.document["pages"][0]["elements"] if e["type"] == "image"]
    assert imgs[0]["assetId"] is None

    dup = designer.post(f"/api/v1/admin/studio/designs/{d['id']}/duplicate/")
    assert dup.status_code == 201 and dup.json()["kind"] == "studio"

    pkg = designer.get(f"/api/v1/admin/studio/designs/{d['id']}/package/")
    assert pkg["Content-Type"] == "application/zip"
    f = io.BytesIO(pkg.content)
    f.name = "monsoon.zip"
    imp = designer.post("/api/v1/admin/studio/import/", {"file": f, "category": "poster"}, multipart=True)
    assert imp.status_code == 201, imp.content
    imported = imp.json()
    assert len(imported["document"]["pages"][0]["elements"]) == 7
    assert imported["document"]["pages"][0]["elements"][0]["assetId"] not in (None, asset)  # re-ingested asset


def _file(data: bytes, name: str):
    f = io.BytesIO(data)
    f.name = name
    return f


def _png_b64(size=8):
    import base64

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", (size, size), (200, 80, 40, 255)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


RICH_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 400 200" width="800" height="400">'
    '<defs><linearGradient id="g"><stop offset="0" stop-color="#ff8800"/><stop offset="1" stop-color="#0044ff"/></linearGradient></defs>'
    '<rect id="bg" x="10" y="10" width="100" height="80" fill="#C0583A" opacity="0.5"/>'
    '<g transform="translate(200,20) scale(2)"><circle cx="20" cy="20" r="15" fill="url(#g)" stroke="#000" stroke-width="2"/></g>'
    '<text x="200" y="150" font-family="Playfair Display, serif" font-size="24" fill="#123456" text-anchor="middle">Hello <tspan>World</tspan></text>'
    '<line x1="300" y1="100" x2="300" y2="190" stroke="#333" stroke-width="3"/>'
    f'<image x="320" y="120" width="60" height="60" xlink:href="data:image/png;base64,{_png_b64()}"/>'
    '<rect x="0" y="0" width="5" height="5" fill="none"/>'
    '</svg>'
).encode()


def test_svg_import_is_fully_editable(designer):
    r = designer.post("/api/v1/admin/studio/import/", {"file": _file(RICH_SVG, "art.svg"), "width": "210", "height": "148"}, multipart=True)
    assert r.status_code == 201, r.content
    design = r.json()
    els = design["document"]["pages"][0]["elements"]
    assert [e["type"] for e in els] == ["graphic", "graphic", "text", "graphic", "image"]
    # Every layer is separately editable but moves as one group
    assert all(not e["locked"] for e in els) and len({e["groupId"] for e in els}) == 1 and els[0]["groupId"]
    rect, circle, text, line, image = els
    # Each shape gets its own box, not the whole page; artwork is centred (aspect 2:1 on a 210×148 page)
    assert rect["x"] == pytest.approx(5.25) and rect["y"] == pytest.approx(26.75)
    assert rect["width"] == pytest.approx(52.5) and rect["height"] == pytest.approx(42)
    assert rect["fill"] == "#C0583A" and rect["opacity"] == pytest.approx(0.5)
    assert circle["fill"] == "#0044FF" and circle["stroke"] == "#000000" and circle["strokeWidth"] > 0  # gradient fallback colour
    assert text["text"] == "Hello World" and text["fontFamily"] == "Playfair Display" and text["align"] == "center"
    assert text["color"] == "#123456" and 4 <= text["fontSize"] <= 400
    assert line["fill"] is None and line["stroke"] == "#333333"
    assert image["assetId"]  # embedded bitmap re-ingested as a photo layer (upscaled to the print minimum)
    # And it prints
    exp = designer.post(f"/api/v1/admin/studio/designs/{design['id']}/export-pdf/")
    assert exp.status_code == 200, exp.content


def test_svg_import_handles_huge_paths_and_bad_files(designer):
    import math
    pts = " ".join(f"L{200 + 150 * math.cos(i / 300):.4f},{200 + 150 * math.sin(i / 700):.4f}" for i in range(3000))
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><path d="M200,200 {pts} Z M10,10 L20,10 L20,20 Z" fill="#111111"/></svg>'
    r = designer.post("/api/v1/admin/studio/import/", {"file": _file(svg.encode(), "big.svg")}, multipart=True)
    assert r.status_code == 201, r.content
    assert all(len(e["path"]) <= 20000 for e in r.json()["document"]["pages"][0]["elements"])
    bad = designer.post("/api/v1/admin/studio/import/", {"file": _file(b"<svg", "x.svg")}, multipart=True)
    assert bad.json()["error"]["code"] == "invalid_svg"
    empty = designer.post("/api/v1/admin/studio/import/", {"file": _file(b'<svg xmlns="http://www.w3.org/2000/svg"/>', "e.svg")}, multipart=True)
    assert empty.json()["error"]["code"] == "empty_svg"
    # Too many parts to stay editable: a clear code the admin UI uses to fall back to an image import
    many = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">' + '<rect x="1" y="1" width="2" height="2"/>' * 250 + "</svg>"
    r = designer.post("/api/v1/admin/studio/import/", {"file": _file(many.encode(), "many.svg")}, multipart=True)
    assert r.json()["error"]["code"] == "svg_too_complex"


@pytest.mark.parametrize("fmt,ext", [("GIF", "gif"), ("BMP", "bmp"), ("TIFF", "tif"), ("PNG", "png"), ("ICO", "ico")])
def test_any_raster_format_imports(designer, fmt, ext):
    from PIL import Image
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 90), (30, 120, 200))  # below the 300px print minimum: gets upscaled
    img.save(buf, fmt)
    r = designer.post("/api/v1/admin/studio/import/", {"file": _file(buf.getvalue(), f"art.{ext}")}, multipart=True)
    assert r.status_code == 201, r.content
    (el,) = r.json()["document"]["pages"][0]["elements"]
    assert el["type"] == "image" and el["assetId"]


def test_pdf_import_makes_one_page_per_pdf_page(designer):
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(300, 200))
    for i in range(3):
        c.drawString(20, 100, f"Page {i + 1}")
        c.showPage()
    c.save()
    r = designer.post("/api/v1/admin/studio/import/", {"file": _file(buf.getvalue(), "brochure.pdf")}, multipart=True)
    assert r.status_code == 201, r.content
    pages = r.json()["document"]["pages"]
    assert len(pages) == 3 and all(p["elements"][0]["type"] == "image" for p in pages)
    ai = designer.post("/api/v1/admin/studio/import/", {"file": _file(buf.getvalue(), "logo.ai")}, multipart=True)
    assert ai.status_code == 201, ai.content
    legacy_ai = designer.post("/api/v1/admin/studio/import/", {"file": _file(b"%!PS-Adobe-3.0", "old.ai")}, multipart=True)
    assert legacy_ai.json()["error"]["code"] == "unsupported_ai"
    garbage = designer.post("/api/v1/admin/studio/import/", {"file": _file(b"not an image", "x.heic")}, multipart=True)
    assert garbage.json()["error"]["code"] == "unreadable_image"


def test_renderer_draws_all_new_elements(make_design):
    design = make_design()
    from apps.designs.models import DesignAsset

    asset = DesignAsset.objects.get(public_id=next(iter(design["assets"])))
    doc = poster_doc(str(asset.public_id))
    pdf = render_document_pdf(doc, {str(asset.public_id): asset}, RenderOptions(dpi=120))
    assert pdf.startswith(b"%PDF") and b"GreatVibes" not in pdf  # hidden layer's font not embedded


def test_resources_endpoint_and_permissions(client, other_client, make_design):
    res = client.get("/api/v1/studio/resources/").json()
    assert len(res["graphic"]) >= 20 and len(res["font_combo"]) >= 10 and len(res["text_preset"]) >= 10
    # Customers cannot use studio endpoints, open studio designs, or order them
    other_client.login("9812300099")
    assert other_client.post("/api/v1/admin/studio/designs/", {"document": poster_doc()}).status_code == 403
    staff = User.objects.create(phone="+919812300002", is_staff=True, staff_role="content_manager")
    d = Design.objects.create(user=staff, kind="studio", category="poster", title="x", document=copy.deepcopy(poster_doc()))
    assert other_client.get(f"/api/v1/designs/{d.public_id}/").status_code == 404
    assert other_client.post("/api/v1/cart/items/", {"design_id": str(d.public_id)}).status_code == 404


def test_generic_designs_skip_calendar_completeness():
    from apps.designs.validation import check_complete

    assert check_complete(poster_doc()) == []
    assert private_storage() is not None
