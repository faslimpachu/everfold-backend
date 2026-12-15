"""
Editor ↔ print parity for calendar date cells.

packages/design-core/test/date-cell.test.ts runs every scenario through the TypeScript engine (the
editor/preview) and writes fixtures/date-cells.json. Here the same inputs go through the Python
engine used by the PDF renderer; the drawing primitives must match, same line breaks, same
shrink-to-fit size, same ellipsis, same marker geometry.
"""
import json
from pathlib import Path

import pytest

from apps.fulfillment.renderer.geometry import layout_date_cell

FIXTURE = Path(__file__).parent / "fixtures" / "date-cells.json"


def _close(a, b, path=""):
    if isinstance(a, float) or isinstance(b, float):
        assert a == pytest.approx(b, abs=1e-6), path
    elif isinstance(a, dict):
        assert a.keys() == b.keys(), f"{path}: keys {sorted(a)} != {sorted(b)}"
        for k in a:
            _close(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), f"{path}: {len(a)} != {len(b)} items"
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{path}[{i}]")
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def _scenarios():
    if not FIXTURE.exists():
        pytest.skip("Run the design-core tests first (npx vitest run in packages/design-core) to generate the fixture")
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return data["base"], data["scenarios"]


def test_fixture_is_substantial():
    _, scenarios = _scenarios()
    assert len(scenarios) > 700


@pytest.mark.parametrize("index", range(720))
def test_python_engine_matches_editor(index):
    base, scenarios = _scenarios()
    if index >= len(scenarios):
        pytest.skip("fewer scenarios in fixture")
    sc = scenarios[index]
    out = layout_date_cell(x=0, y=0, width=sc["cell"]["width"], height=sc["cell"]["height"], day=sc["day"], style={**base, **sc["style"]},
                           labels=sc["labels"], event=sc["event"],
                           holiday=sc.get("holiday"), reserve_labels=sc.get("reserveLabels"),
                           base_color=sc["holiday"]["text"] if sc.get("holiday") else "#222222")
    _close(out, sc["output"], sc["name"])
