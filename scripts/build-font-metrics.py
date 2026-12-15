"""
Generate packages/design-core/src/font-metrics.json from the bundled print fonts (assets/fonts).

Both renderers lay out calendar text with these advance widths (TypeScript in the editor,
Python in the PDF renderer), so line breaks, shrink-to-fit and ellipsis decisions are identical
in the preview and the print file. Re-run after adding fonts:  python scripts/build-font-metrics.py
Requires fontTools (pip install fonttools).
"""
import json
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "packages" / "design-core" / "src" / "fonts.json"
OUT = ROOT / "packages" / "design-core" / "src" / "font-metrics.json"
FONT_DIR = ROOT / "assets" / "fonts"

RANGES = [(0x20, 0x7E), (0xA0, 0xFF), (0x2010, 0x2027), (0x20B9, 0x20B9), (0x0D00, 0x0D7F)]


def metrics(path: Path) -> dict:
    font = TTFont(path)
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    widths: dict[str, int] = {}
    for start, end in RANGES:
        for cp in range(start, end + 1):
            glyph = cmap.get(cp)
            if glyph:
                widths[chr(cp)] = hmtx[glyph][0]
    # Fallback for unmapped characters: the width of "n" (or the average of what we have).
    fallback = widths.get("n") or round(sum(widths.values()) / max(1, len(widths)))
    return {"upm": upm, "fallback": fallback, "widths": widths}


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for f in manifest["fonts"]:
        out[f["family"]] = {weight: metrics(FONT_DIR / file) for weight, file in f["files"].items()}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB, {len(out)} families)")


if __name__ == "__main__":
    main()
