"""Editor ↔ print parity for pattern elements (fixture written by packages/design-core/test/pattern.test.ts)."""
import json
from pathlib import Path

import pytest

from apps.fulfillment.renderer.pattern import pattern_primitives

from .test_date_cell_parity import _close

FIXTURE = Path(__file__).parent / "fixtures" / "patterns.json"


def _cases():
    if not FIXTURE.exists():
        pytest.skip("Run the design-core tests first to generate the fixture")
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("index", range(49))
def test_python_patterns_match_editor(index):
    cases = _cases()
    if index >= len(cases):
        pytest.skip("fewer cases")
    case = cases[index]
    _close(pattern_primitives(case["input"]), case["output"], f"{case['input']['pattern']}#{index}")


def test_pattern_element_renders_into_pdf():
    from apps.fulfillment.renderer.pdf import RenderOptions, render_document_pdf

    doc = {
        "schemaVersion": 1, "page": {"widthMm": 100, "heightMm": 100, "bleedMm": 3, "safeMm": 5, "dpi": 300},
        "calendar": {"year": 2027, "weekStart": 1, "locale": "en", "weekendDays": [0]}, "events": [], "meta": {"title": "Pattern test"},
        "pages": [{"id": "p1", "kind": "page", "month": None, "background": "#FFFFFF", "layoutId": None, "elements": [
            {"id": "a", "type": "pattern", "name": "user:Waves", "x": 0, "y": 0, "width": 100, "height": 100, "rotation": 15, "opacity": 1,
             "locked": False, "pattern": "waves", "scale": 8, "density": 0.6, "angle": 0, "color": "#2F5BEA", "background": "#F3F5F8", "lineWidth": 0.4},
            {"id": "b", "type": "text", "name": "user:Year", "x": 10, "y": 30, "width": 80, "height": 30, "rotation": 0, "opacity": 1, "locked": False,
             "text": "2027", "binding": None, "role": "custom", "fontFamily": "Inter", "fontWeight": "bold", "fontSize": 60, "color": "#0E1525",
             "align": "center", "lineHeight": 1, "letterSpacing": 0, "uppercase": False, "strokeColor": "#0E1525", "strokeWidth": 0.4, "hollow": True,
             "backgroundColor": None},
        ]}],
    }
    pdf = render_document_pdf(doc, {}, RenderOptions(dpi=150))
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000
