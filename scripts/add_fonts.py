"""Add more Google Fonts (SIL OFL) to the shared font library.

For each candidate: download it from the google/fonts repository, make static Regular (and Bold
when the family has one) TTFs in assets/fonts, and append it to packages/design-core/src/fonts.json.
Candidates that cannot be fetched or converted are skipped and reported, never half-added.
Then run:  python scripts/build-font-metrics.py   (print/preview text metrics)

Usage:  apps/api/.venv/Scripts/python scripts/add_fonts.py
"""
from __future__ import annotations

import json
import sys
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_fonts import MANIFEST, OUT, WEIGHTS, fetch  # noqa: E402

# family, category, tags, google/fonts source ("a|b" = separate static Regular|Bold files), has bold
CANDIDATES: list[tuple[str, str, list[str], str, bool]] = [
    # Standard: clear, everyday text faces
    ("Open Sans", "sans", ["standard", "modern-sans"], "ofl/opensans/OpenSans[wdth,wght].ttf", True),
    ("Lato", "sans", ["standard", "modern-sans"], "ofl/lato/Lato-Regular.ttf|ofl/lato/Lato-Bold.ttf", True),
    ("Nunito", "sans", ["standard", "minimal"], "ofl/nunito/Nunito[wght].ttf", True),
    ("Work Sans", "sans", ["standard", "modern-sans"], "ofl/worksans/WorkSans[wght].ttf", True),
    ("Raleway", "sans", ["standard", "minimal"], "ofl/raleway/Raleway[wght].ttf", True),
    ("Rubik", "sans", ["standard", "modern-sans"], "ofl/rubik/Rubik[wght].ttf", True),
    ("Karla", "sans", ["standard", "minimal"], "ofl/karla/Karla[wght].ttf", True),
    ("Mulish", "sans", ["standard", "minimal"], "ofl/mulish/Mulish[wght].ttf", True),
    ("Quicksand", "sans", ["standard", "minimal"], "ofl/quicksand/Quicksand[wght].ttf", True),
    ("Merriweather", "serif", ["standard", "elegant-serif"], "ofl/merriweather/Merriweather[opsz,wdth,wght].ttf", True),
    ("Source Serif 4", "serif", ["standard", "editorial"], "ofl/sourceserif4/SourceSerif4[opsz,wght].ttf", True),
    ("Crimson Pro", "serif", ["standard", "elegant-serif"], "ofl/crimsonpro/CrimsonPro[wght].ttf", True),
    # Professional: corporate, geometric, technical
    ("Outfit", "sans", ["professional", "modern-sans"], "ofl/outfit/Outfit[wght].ttf", True),
    ("Sora", "sans", ["professional", "modern-sans"], "ofl/sora/Sora[wght].ttf", True),
    ("Space Grotesk", "sans", ["professional", "modern-sans"], "ofl/spacegrotesk/SpaceGrotesk[wght].ttf", True),
    ("Urbanist", "sans", ["professional", "minimal"], "ofl/urbanist/Urbanist[wght].ttf", True),
    ("Lexend", "sans", ["professional", "modern-sans"], "ofl/lexend/Lexend[wght].ttf", True),
    ("Figtree", "sans", ["professional", "modern-sans"], "ofl/figtree/Figtree[wght].ttf", True),
    ("Archivo", "sans", ["professional", "modern-sans"], "ofl/archivo/Archivo[wdth,wght].ttf", True),
    ("IBM Plex Sans", "sans", ["professional", "modern-sans"], "ofl/ibmplexsans/IBMPlexSans-Regular.ttf|ofl/ibmplexsans/IBMPlexSans-Bold.ttf", True),
    ("Barlow", "sans", ["professional", "modern-sans"], "ofl/barlow/Barlow-Regular.ttf|ofl/barlow/Barlow-Bold.ttf", True),
    ("Oswald", "display", ["professional", "display"], "ofl/oswald/Oswald[wght].ttf", True),
    ("Spectral", "serif", ["professional", "editorial"], "ofl/spectral/Spectral-Regular.ttf|ofl/spectral/Spectral-Bold.ttf", True),
    # Premium: luxury and editorial display
    ("Bodoni Moda", "serif", ["premium", "luxury", "editorial"], "ofl/bodonimoda/BodoniModa[opsz,wght].ttf", True),
    ("EB Garamond", "serif", ["premium", "elegant-serif", "vintage"], "ofl/ebgaramond/EBGaramond[wght].ttf", True),
    ("Fraunces", "serif", ["premium", "editorial", "display"], "ofl/fraunces/Fraunces[SOFT,WONK,opsz,wght].ttf", True),
    ("Prata", "serif", ["premium", "luxury"], "ofl/prata/Prata-Regular.ttf", False),
    ("Marcellus", "serif", ["premium", "luxury", "vintage"], "ofl/marcellus/Marcellus-Regular.ttf", False),
    ("Italiana", "display", ["premium", "luxury", "minimal"], "ofl/italiana/Italiana-Regular.ttf", False),
    ("Gilda Display", "serif", ["premium", "luxury"], "ofl/gildadisplay/GildaDisplay-Regular.ttf", False),
    ("Bellefair", "serif", ["premium", "luxury", "minimal"], "ofl/bellefair/Bellefair-Regular.ttf", False),
    ("Cormorant Infant", "serif", ["premium", "elegant-serif"], "ofl/cormorantinfant/CormorantInfant[wght].ttf", True),
    ("Syne", "display", ["premium", "display", "modern-sans"], "ofl/syne/Syne[wght].ttf", True),
    ("Unbounded", "display", ["premium", "display"], "ofl/unbounded/Unbounded[wght].ttf", True),
    # Creative: script, handwritten, playful display
    ("Pacifico", "script", ["creative", "script"], "ofl/pacifico/Pacifico-Regular.ttf", False),
    ("Sacramento", "script", ["creative", "script"], "ofl/sacramento/Sacramento-Regular.ttf", False),
    ("Allura", "script", ["creative", "script", "decorative"], "ofl/allura/Allura-Regular.ttf", False),
    ("Parisienne", "script", ["creative", "script", "decorative"], "ofl/parisienne/Parisienne-Regular.ttf", False),
    ("Pinyon Script", "script", ["creative", "script", "luxury"], "ofl/pinyonscript/PinyonScript-Regular.ttf", False),
    ("Playball", "script", ["creative", "script"], "ofl/playball/Playball-Regular.ttf", False),
    ("Lobster", "script", ["creative", "display", "vintage"], "ofl/lobster/Lobster-Regular.ttf", False),
    ("Kalam", "script", ["creative", "handwritten"], "ofl/kalam/Kalam-Regular.ttf|ofl/kalam/Kalam-Bold.ttf", True),
    ("Patrick Hand", "script", ["creative", "handwritten"], "ofl/patrickhand/PatrickHand-Regular.ttf", False),
    ("Indie Flower", "script", ["creative", "handwritten"], "ofl/indieflower/IndieFlower-Regular.ttf", False),
    ("Shadows Into Light", "script", ["creative", "handwritten"], "ofl/shadowsintolight/ShadowsIntoLight.ttf", False),
    ("Amatic SC", "display", ["creative", "handwritten", "display"], "ofl/amaticsc/AmaticSC-Regular.ttf|ofl/amaticsc/AmaticSC-Bold.ttf", True),
    ("Anton", "display", ["creative", "display"], "ofl/anton/Anton-Regular.ttf", False),
    ("Righteous", "display", ["creative", "display", "vintage"], "ofl/righteous/Righteous-Regular.ttf", False),
    ("Alfa Slab One", "display", ["creative", "display", "vintage"], "ofl/alfaslabone/AlfaSlabOne-Regular.ttf", False),
    ("Shrikhand", "display", ["creative", "display", "decorative"], "ofl/shrikhand/Shrikhand-Regular.ttf", False),
    ("Fredoka", "sans", ["creative", "display"], "ofl/fredoka/Fredoka[wdth,wght].ttf", True),
]

# Existing fonts join the four headline groups too.
EXISTING_GROUPS = {
    "Inter": "standard", "Manrope": "standard", "DM Sans": "standard", "Montserrat": "standard", "Poppins": "standard", "Lora": "standard",
    "Plus Jakarta Sans": "professional", "Josefin Sans": "professional", "Libre Baskerville": "professional", "Bebas Neue": "professional",
    "Playfair Display": "premium", "Cormorant Garamond": "premium", "Instrument Serif": "premium", "DM Serif Display": "premium", "Cinzel": "premium", "Abril Fatface": "premium",
    "Dancing Script": "creative", "Great Vibes": "creative", "Caveat": "creative",
}


def file_stem(family: str) -> str:
    return family.replace(" ", "")


def make_static(data: bytes, weight: str) -> TTFont:
    tt = TTFont(BytesIO(data))
    if "fvar" not in tt:
        return tt
    loc = {}
    for axis in tt["fvar"].axes:
        loc[axis.axisTag] = max(axis.minValue, min(axis.maxValue, WEIGHTS[weight])) if axis.axisTag == "wght" else axis.defaultValue
    return instancer.instantiateVariableFont(tt, loc, updateFontNames=True)


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    have = {f["family"] for f in manifest["fonts"]}
    for f in manifest["fonts"]:
        group = EXISTING_GROUPS.get(f["family"])
        if group and group not in f.get("tags", []):
            f["tags"] = [group, *f.get("tags", [])]
    added, failed = [], []
    for family, category, tags, source, bold in CANDIDATES:
        if family in have:
            continue
        stem = file_stem(family)
        files = {"normal": f"{stem}-Regular.ttf", **({"bold": f"{stem}-Bold.ttf"} if bold else {})}
        try:
            parts = source.split("|")
            if len(parts) > 1:
                blobs = {w: fetch(src) for w, src in zip(files, parts)}
                fonts = {w: TTFont(BytesIO(b)) for w, b in blobs.items()}
            else:
                data = fetch(parts[0])
                fonts = {w: make_static(data, w) for w in files}
            for w, tt in fonts.items():
                cmap = tt.getBestCmap() or {}
                if not all(ord(c) in cmap for c in "Aa0123456789"):
                    raise ValueError("missing basic Latin glyphs")
            for w, tt in fonts.items():
                tt.save(OUT / files[w])
        except Exception as exc:  # skip this one, keep going
            failed.append(f"{family}: {exc}")
            continue
        manifest["fonts"].append({"family": family, "category": category, "tags": tags, "files": files, "source": source, "license": "OFL-1.1"})
        added.append(family)
        print(f"  + {family}", flush=True)
    MANIFEST.write_text(_dump(manifest), encoding="utf-8")
    print(f"added {len(added)}, skipped {len(failed)}")
    for f in failed:
        print("  skipped", f)
    return 0


def _dump(manifest: dict) -> str:
    lines = ['{', f'  "comment": {json.dumps(manifest["comment"])},', '  "fonts": [']
    rows = [f"    {json.dumps(f, ensure_ascii=False)}" for f in manifest["fonts"]]
    return "\n".join(lines) + "\n" + ",\n".join(rows) + "\n  ]\n}\n"


if __name__ == "__main__":
    raise SystemExit(main())
