"""Font registry shared with the frontend (packages/design-core/src/fonts.json)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings


@lru_cache(maxsize=4)
def _manifest_for(path: str, mtime_ns: int) -> dict[str, dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {f["family"]: f for f in data["fonts"]}


def font_manifest() -> dict[str, dict]:
    """Cached per file version: fonts added to fonts.json are accepted without restarting the server."""
    path = Path(settings.FONT_MANIFEST)
    return _manifest_for(str(path), path.stat().st_mtime_ns)


def allowed_families() -> set[str]:
    return set(font_manifest().keys())


def font_file(family: str, weight: str = "normal") -> Path | None:
    font = font_manifest().get(family)
    if not font:
        return None
    filename = font["files"].get(weight) or font["files"].get("normal")
    path = Path(settings.FONT_DIR) / filename
    return path if path.exists() else None


def is_complex_script(family: str) -> bool:
    return bool(font_manifest().get(family, {}).get("complexScript"))
