import copy

import pytest

from apps.designs.models import DesignAsset
from apps.fulfillment.renderer.pdf import RenderOptions, render_document_pdf
from apps.fulfillment.renderer.preflight import run_preflight

pytestmark = pytest.mark.django_db


def _assets(design):
    return {str(a.public_id): a for a in DesignAsset.objects.filter(public_id__in=design["assets"].keys())}


def test_preflight_passes_for_good_design_and_renders(make_design):
    design = make_design(photo_size=(4000, 3000))
    report = run_preflight(design["document"], _assets(design), design["variant"]["page"])
    assert report["passed"], report["errors"]
    pdf = render_document_pdf(design["document"], _assets(design), RenderOptions(dpi=150))
    assert pdf.startswith(b"%PDF")


def test_preflight_flags_low_resolution(make_design):
    design = make_design(photo_size=(600, 400))
    report = run_preflight(design["document"], _assets(design))
    codes = {i["code"] for i in report["errors"] + report["warnings"]}
    assert "low_resolution" in codes


def test_preflight_flags_missing_month_missing_image_and_font(make_design):
    design = make_design()
    doc = copy.deepcopy(design["document"])
    doc["pages"].pop()  # remove December
    report = run_preflight(doc, {})
    codes = {i["code"] for i in report["errors"]}
    assert {"missing_month", "missing_image"} <= codes
    doc = copy.deepcopy(design["document"])
    text = next(e for e in doc["pages"][1]["elements"] if e["type"] == "text")
    text["fontFamily"] = "Not A Font"
    assert "missing_font" in {i["code"] for i in run_preflight(doc, _assets(design))["errors"]}


def test_preflight_blocks_malayalam_without_shaping(make_design):
    design = make_design()
    doc = copy.deepcopy(design["document"])
    doc["calendar"]["locale"] = "ml"
    assert "complex_script" in {i["code"] for i in run_preflight(doc, _assets(design))["errors"]}


def test_preflight_blocks_malayalam_special_date_names_without_shaping(make_design):
    design = make_design()
    doc = copy.deepcopy(design["document"])
    year = doc["calendar"]["year"]
    doc["events"] = [{"id": "e1", "title": "അമ്മയുടെ ജന്മദിനം", "date": f"{year}-03-03", "description": "", "kind": "birthday",
                      "color": "#182B3A", "marker": "soft", "recurring": True}]
    errors = run_preflight(doc, _assets(design))["errors"]
    assert [e for e in errors if e["code"] == "complex_script" and "Special date" in e["message"]]
    doc["events"][0]["title"] = "Amma's Birthday"
    assert "complex_script" not in {i["code"] for i in run_preflight(doc, _assets(design))["errors"]}


def test_preflight_page_size_mismatch(make_design):
    design = make_design()
    report = run_preflight(design["document"], _assets(design), {"widthMm": 297, "heightMm": 420})
    assert "page_size_mismatch" in {i["code"] for i in report["errors"]}
