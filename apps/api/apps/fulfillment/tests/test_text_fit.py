import copy

import pypdfium2 as pdfium
import pytest

from apps.fulfillment.renderer.pdf import RenderOptions, render_document_pdf
from apps.fulfillment.renderer.text_layout import fit_single_line_size, measure_text

# Same cases as packages/design-core/test/text-fit.test.ts (editor and PDF must agree).
CASES = [
    ("JANUARY", "Montserrat", "bold", 60, 0, 60, 32.81),
    ("JANUARY", "Montserrat", "bold", 60, 0, 200, 60),
    ("SEPTEMBER", "Inter", "normal", 48, 2, 55, 22.78),
    ("May", "Playfair Display", "normal", 40, 0, 30, 40),
    ("2027", "Inter", "bold", 30, 4, 20, 15.85),
    ("December 2027", "Inter", "normal", 24, 0, 0, 24),
]


@pytest.mark.parametrize("text,family,weight,size,ls,width,expected", CASES)
def test_fit_single_line_size_matches_editor(text, family, weight, size, ls, width, expected):
    assert fit_single_line_size(text, family, weight, size, ls, width) == expected


def test_shrunk_month_name_fits():
    size = fit_single_line_size("SEPTEMBER", "Montserrat", "bold", 72, 0, 50)
    assert size < 72 and measure_text("SEPTEMBER", "Montserrat", size, "bold") <= 50


@pytest.mark.django_db
def test_pdf_prints_a_too_wide_month_name_on_one_line(make_design):
    design = make_design(with_photo=False)
    doc = copy.deepcopy(design["document"])
    month = next(p for p in doc["pages"] if p.get("kind") == "month")
    doc["pages"] = [month]
    month["elements"] = [{**e, "fontSize": 90, "width": 40, "fontFamily": "Inter", "fontWeight": "bold"}
                         for e in month["elements"] if e["type"] == "text" and e.get("binding") == "monthName"]
    assert month["elements"], "template has a month-name text"
    pdf = pdfium.PdfDocument(render_document_pdf(doc, {}, RenderOptions()))
    text = pdf[0].get_textpage().get_text_range().strip()
    assert text.replace("\r", "").count("\n") == 0 and text.upper() == "JANUARY"
