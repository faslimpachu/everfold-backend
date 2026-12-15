"""Server-side design document validation (never trust the browser)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from jsonschema import Draft202012Validator

from common.exceptions import DomainError
from common.fonts import allowed_families

MAX_DOCUMENT_BYTES = 1_000_000


@lru_cache(maxsize=4)
def _validator_for(path: str, mtime_ns: int) -> Draft202012Validator:
    schema = json.loads(Path(path).read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _validator() -> Draft202012Validator:
    """Cached per schema-file version: a schema update (new bindings, styles) applies without restarting the server."""
    path = Path(settings.DESIGN_SCHEMA_PATH)
    return _validator_for(str(path), path.stat().st_mtime_ns)


def iter_elements(document: dict):
    for page_index, page in enumerate(document.get("pages", [])):
        for el in page.get("elements", []):
            yield page_index, page, el


def referenced_asset_ids(document: dict) -> set[str]:
    return {el["assetId"] for _, _, el in iter_elements(document) if el.get("type") == "image" and el.get("assetId")}


def validate_document(document: dict) -> None:
    """Raise DomainError(code=invalid_design) with readable messages if the document is invalid."""
    if not isinstance(document, dict):
        raise DomainError("Design must be an object", code="invalid_design")
    if len(json.dumps(document)) > MAX_DOCUMENT_BYTES:
        raise DomainError("Design is too large", code="invalid_design")
    errors = sorted(_validator().iter_errors(document), key=lambda e: list(e.absolute_path))
    if errors:
        messages = [f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}" for e in errors[:10]]
        raise DomainError("Design document is invalid", code="invalid_design", extra={"details": messages})

    problems: list[str] = []
    fonts = allowed_families()
    seen_ids: set[str] = set()
    for page_index, page in enumerate(document["pages"]):
        if page["kind"] == "month" and page["month"] is None:
            problems.append(f"pages/{page_index}: month page without month")
        if page["id"] in seen_ids:
            problems.append(f"pages/{page_index}: duplicate page id")
        seen_ids.add(page["id"])
    for page_index, _page, el in iter_elements(document):
        if el["id"] in seen_ids:
            problems.append(f"pages/{page_index}: duplicate element id {el['id']}")
        seen_ids.add(el["id"])
        family = el.get("fontFamily") or (el.get("style") or {}).get("fontFamily")
        if family and family not in fonts:
            problems.append(f"pages/{page_index}: font '{family}' is not available")
    for theme_font in (document["theme"]["headingFont"], document["theme"]["bodyFont"]):
        if theme_font not in fonts:
            problems.append(f"theme: font '{theme_font}' is not available")
    if problems:
        raise DomainError("Design document is invalid", code="invalid_design", extra={"details": problems[:10]})


def check_complete(document: dict) -> list[str]:
    """Completeness rules required before a design can be added to the cart."""
    problems = []
    if document.get("category", "calendar") != "calendar":
        return problems
    months = {p.get("month") for p in document.get("pages", []) if p.get("kind") == "month"}
    missing = [m for m in range(1, 13) if m not in months]
    if missing:
        problems.append(f"Missing month pages: {', '.join(map(str, missing))}")
    if document.get("calendar", {}).get("year") != settings.CALENDAR_YEAR:
        problems.append(f"Calendar year must be {settings.CALENDAR_YEAR}")
    return problems
