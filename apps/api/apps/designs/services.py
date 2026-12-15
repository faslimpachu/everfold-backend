from __future__ import annotations

import copy
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.catalog.models import ProductVariant
from apps.design_templates.models import TemplateVersion
from common.exceptions import ConflictError, DomainError

from .models import Design, DesignAsset, DesignVersion, PersonalEvent
from .validation import referenced_asset_ids, validate_document

CHECKPOINT_INTERVAL = timedelta(minutes=30)


def _apply_variant(document: dict, variant: ProductVariant, *, strict: bool) -> dict:
    """The variant is authoritative for product binding and print geometry."""
    spec = variant.page_spec()
    page = document.get("page") or {}
    if strict and (abs(page.get("widthMm", 0) - spec["widthMm"]) > 0.5 or abs(page.get("heightMm", 0) - spec["heightMm"]) > 0.5):
        raise DomainError("This design doesn't match the selected calendar size.", code="format_mismatch")
    document["page"] = spec
    document["product"] = {"productId": variant.product_id, "variantId": variant.pk, "formatCode": variant.format_code}
    return document


def _check_asset_ownership(document: dict, *, user, guest_key: str | None, design: Design | None = None) -> None:
    ids = referenced_asset_ids(document)
    if not ids:
        return
    qs = DesignAsset.objects.filter(public_id__in=ids, deleted_at__isnull=True)
    if user is not None and user.is_authenticated:
        owned = set(qs.filter(user=user).values_list("public_id", flat=True))
    else:
        owned = set(qs.filter(user__isnull=True, guest_key=guest_key).values_list("public_id", flat=True))
    # Assets already part of this design remain valid (e.g. a staff member editing a template)
    if design is not None:
        previous = referenced_asset_ids(design.document)
        owned |= {a for a in qs.values_list("public_id", flat=True) if str(a) in previous}
    missing = ids - {str(a) for a in owned}
    if missing:
        raise DomainError("Some photos in this design are not available. Please re-upload them.", code="asset_not_owned", extra={"assets": sorted(missing)})


def _sync_events(design: Design) -> None:
    rows = []
    for ev in design.document.get("events", []):
        try:
            d = date.fromisoformat(ev["date"])
        except (ValueError, KeyError):
            continue
        rows.append(
            PersonalEvent(design=design, user=design.user, event_id=ev["id"], title=ev["title"][:60], date=d,
                          description=ev.get("description", "")[:200], kind=ev.get("kind", "reminder"), recurring=bool(ev.get("recurring")))
        )
    PersonalEvent.objects.filter(design=design).delete()
    PersonalEvent.objects.bulk_create(rows)


def create_design(*, variant: ProductVariant, user, guest_key: str | None, template_version: TemplateVersion | None = None,
                  document: dict | None = None, title: str | None = None) -> Design:
    if not variant.is_active or not variant.product.is_purchasable:
        raise DomainError("This product is not available right now.", code="product_unavailable")
    if document is None:
        if template_version is None:
            raise DomainError("Choose a template to start from.", code="template_required")
        document = copy.deepcopy(template_version.document)
    if template_version is not None:
        if template_version.template.format_code != variant.format_code:
            raise DomainError("This template doesn't fit the selected size.", code="format_mismatch")
        from apps.design_templates.compat import is_compatible

        if not is_compatible(template_version.template, variant.product):
            raise DomainError("This design can't be printed as the selected product.", code="incompatible_product")
        document["template"] = {
            "templateId": template_version.template_id,
            "versionId": template_version.pk,
            "version": template_version.version,
            "slug": template_version.template.slug,
        }
    document = _apply_variant(document, variant, strict=True)
    document.setdefault("meta", {})["updatedAt"] = timezone.now().isoformat()
    if title:
        document["meta"]["title"] = title[:120]
    validate_document(document)
    _check_asset_ownership(document, user=user, guest_key=guest_key)
    with transaction.atomic():
        design = Design.objects.create(
            user=user if user is not None and user.is_authenticated else None,
            guest_key=None if user is not None and user.is_authenticated else guest_key,
            title=(title or document["meta"].get("title") or "My 2027 Calendar")[:120],
            product=variant.product,
            variant=variant,
            template_version=template_version,
            document=document,
        )
        _sync_events(design)
    return design


def save_design(design: Design, document: dict, base_revision: int, *, user, guest_key: str | None, title: str | None = None) -> Design:
    with transaction.atomic():
        locked = Design.objects.select_for_update().get(pk=design.pk)
        if locked.revision != base_revision:
            raise ConflictError(
                "This design was changed on another device or tab.",
                code="revision_conflict",
                extra={"currentRevision": locked.revision, "updatedAt": locked.updated_at.isoformat()},
            )
        if locked.variant_id:
            document = _apply_variant(document, locked.variant, strict=True)
            document["product"]["productId"] = locked.product_id
        document["meta"]["updatedAt"] = timezone.now().isoformat()
        validate_document(document)
        if locked.kind != "studio" and not locked.is_template_draft:
            _check_asset_ownership(document, user=user, guest_key=guest_key, design=locked)
        now = timezone.now()
        last_version = locked.versions.order_by("-created_at").first()
        if last_version is None or now - last_version.created_at > CHECKPOINT_INTERVAL:
            _create_version(locked, "checkpoint")
        locked.document = document
        locked.revision += 1
        locked.last_autosaved_at = now
        if title:
            locked.title = title[:120]
            locked.document["meta"]["title"] = locked.title
        locked.save()
        _sync_events(locked)
    return locked


def _create_version(design: Design, reason: str, label: str = "") -> DesignVersion:
    next_no = (design.versions.aggregate(m=Max("version"))["m"] or 0) + 1
    return DesignVersion.objects.create(design=design, version=next_no, revision=design.revision, document=copy.deepcopy(design.document),
                                        reason=reason, label=label[:80])


def create_version(design: Design, reason: str = "manual", label: str = "") -> DesignVersion:
    with transaction.atomic():
        locked = Design.objects.select_for_update().get(pk=design.pk)
        return _create_version(locked, reason, label)


def restore_version(design: Design, version_no: int, base_revision: int) -> Design:
    with transaction.atomic():
        locked = Design.objects.select_for_update().get(pk=design.pk)
        if locked.revision != base_revision:
            raise ConflictError("This design changed since you opened it.", code="revision_conflict", extra={"currentRevision": locked.revision})
        version = locked.versions.filter(version=version_no).first()
        if version is None:
            raise DomainError("Version not found", code="not_found", status_code=404)
        _create_version(locked, "restore", f"Before restoring v{version_no}")
        locked.document = copy.deepcopy(version.document)
        locked.revision += 1
        locked.save()
        _sync_events(locked)
    return locked


def duplicate_design(design: Design, *, user, guest_key: str | None) -> Design:
    document = copy.deepcopy(design.document)
    document["meta"]["title"] = f"{design.title} (copy)"[:120]
    return Design.objects.create(
        user=design.user,
        guest_key=design.guest_key,
        kind=design.kind,
        category=design.category,
        is_template_draft=design.is_template_draft,
        title=document["meta"]["title"],
        product=design.product,
        variant=design.variant,
        template_version=design.template_version,
        document=document,
    )


def claim_guest_designs(user, guest_key: str) -> None:
    Design.objects.filter(user__isnull=True, guest_key=guest_key).update(user=user, guest_key=None)
    DesignAsset.objects.filter(user__isnull=True, guest_key=guest_key).update(user=user, guest_key=None)
    PersonalEvent.objects.filter(design__user=user, user__isnull=True).update(user=user)
