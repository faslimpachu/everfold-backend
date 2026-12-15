"""Download the OFL fonts listed in packages/design-core/src/fonts.json from the
google/fonts repository and produce static Regular/Bold TTFs in assets/fonts.

The same TTF files are used by the browser preview (served from /fonts) and the
production PDF renderer, so text metrics match across both pipelines.

Usage:  apps/api/.venv/Scripts/python scripts/fetch_fonts.py
Requires: fonttools (in apps/api/requirements.txt)
"""
from __future__ import annotations

import json
import sys
import urllib.request
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages" / "design-core" / "src" / "fonts.json"
OUT = ROOT / "assets" / "fonts"
BASE = "https://raw.githubusercontent.com/google/fonts/main/"
WEIGHTS = {"normal": 400, "bold": 700}


def fetch(path: str) -> bytes:
    url = BASE + urllib.request.quote(path)
    with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 - fixed trusted host
        return resp.read()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fonts = json.loads(MANIFEST.read_text(encoding="utf-8"))["fonts"]
    failures = 0
    for font in fonts:
        sources = font["source"].split("|")
        try:
            if len(sources) > 1:
                # Separate static files listed in the same order as files (normal, bold)
                for (weight, filename), src in zip(font["files"].items(), sources):
                    (OUT / filename).write_bytes(fetch(src))
                    print(f"  {filename}")
                continue
            data = fetch(sources[0])
            tt = TTFont(BytesIO(data))
            if "fvar" not in tt:
                (OUT / font["files"]["normal"]).write_bytes(data)
                print(f"  {font['files']['normal']}")
                continue
            axes = {a.axisTag: a for a in tt["fvar"].axes}
            for weight, filename in font["files"].items():
                loc = {}
                for tag, axis in axes.items():
                    if tag == "wght":
                        loc[tag] = max(axis.minValue, min(axis.maxValue, WEIGHTS[weight]))
                    else:
                        loc[tag] = axis.defaultValue
                static = instancer.instantiateVariableFont(TTFont(BytesIO(data)), loc, updateFontNames=True)
                static.save(OUT / filename)
                print(f"  {filename}")
        except Exception as exc:  # report and continue with the remaining fonts
            failures += 1
            print(f"FAILED {font['family']}: {exc}", file=sys.stderr)
    (OUT / "LICENSES.md").write_text(
        "All fonts in this directory are licensed under the SIL Open Font License 1.1 and\n"
        "were obtained from https://github.com/google/fonts. See fonts.json for sources.\n",
        encoding="utf-8",
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
