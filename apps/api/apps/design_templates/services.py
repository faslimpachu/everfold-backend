from __future__ import annotations

import copy

from django.db import transaction
from django.db.models import Max

from apps.designs.validation import iter_elements, validate_document

from .models import Template, TemplateElement, TemplateVersion


def _strip_customer_content(document: dict) -> dict:
    """Templates must never carry customer photos or personal events."""
    doc = copy.deepcopy(document)
    doc["events"] = []
    doc["template"] = None
    doc["meta"] = {"title": doc.get("meta", {}).get("title", ""), "familyName": "", "updatedAt": None}
    for _, _, el in iter_elements(doc):
        if el.get("type") == "image":
            el["assetId"] = None
            el["placeholder"] = True
            el["crop"] = {"zoom": 1, "panX": 0.5, "panY": 0.5, "rotate": 0}
    return doc


@transaction.atomic
def publish_version(template: Template, document: dict, *, user=None, notes: str = "", allowed_fonts=None, palette=None,
                    make_current: bool = True) -> TemplateVersion:
    doc = _strip_customer_content(document)
    validate_document(doc)
    if doc["product"].get("formatCode") and doc["product"]["formatCode"] != template.format_code:
        raise ValueError("Template format does not match document format")
    next_no = (template.versions.aggregate(m=Max("version"))["m"] or 0) + 1
    doc["template"] = {"templateId": template.pk, "versionId": None, "version": next_no, "slug": template.slug}
    version = TemplateVersion.objects.create(
        template=template, version=next_no, document=doc, created_by=user, notes=notes[:255],
        allowed_fonts=allowed_fonts or sorted({doc["theme"]["headingFont"], doc["theme"]["bodyFont"]}),
        palette=palette or [doc["theme"][k] for k in ("text", "primary", "accent", "muted", "background")],
    )
    TemplateElement.objects.bulk_create(_index_elements(version, doc))
    if make_current:
        template.current_version = version
        template.save(update_fields=["current_version", "updated_at"])
    return version


def _index_elements(version: TemplateVersion, doc: dict) -> list[TemplateElement]:
    rows = []
    role_for = {"image": "photo", "text": "text", "calendarGrid": "calendar", "shape": "decoration"}
    for page_index, _page, el in iter_elements(doc):
        rows.append(TemplateElement(
            template_version=version, page_index=page_index, element_id=el["id"], element_type=el["type"],
            role=role_for.get(el["type"], "decoration"), label=el.get("name", "")[:80],
            config={k: el[k] for k in ("x", "y", "width", "height") if k in el},
        ))
    return rows
