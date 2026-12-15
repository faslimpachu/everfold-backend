from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from apps.audit.services import audit
from apps.calendars.services import holidays_for_document
from apps.designs.models import DesignAsset
from apps.designs.validation import referenced_asset_ids
from apps.orders.models import Order, OrderStatus
from apps.orders.state_machine import transition
from common.exceptions import DomainError
from common.storage import private_storage

from .models import FulfillmentPartner, PrintJob
from .renderer.pdf import RenderError, RenderOptions, render_document_pdf
from .renderer.preflight import run_preflight

logger = logging.getLogger(__name__)


def create_print_jobs(order: Order) -> list[PrintJob]:
    partner = FulfillmentPartner.objects.filter(is_active=True, is_default=True).first()
    jobs = []
    for item in order.items.all():
        job, _ = PrintJob.objects.get_or_create(order=order, order_item=item, defaults={"partner": partner,
                                                "production_cost": item.unit_cost * item.quantity})
        jobs.append(job)
    return jobs


def _assets_for(document: dict) -> dict:
    ids = referenced_asset_ids(document)
    return {str(a.public_id): a for a in DesignAsset.objects.filter(public_id__in=ids)}


def holidays_for(document: dict) -> list[dict]:
    return holidays_for_document(document)


def render_job(job: PrintJob) -> PrintJob:
    """Preflight then render the production PDF. Safe to re-run (regenerates the file)."""
    with transaction.atomic():
        job = PrintJob.objects.select_for_update().get(pk=job.pk)
        if job.status in ("approved", "sent", "printing", "printed"):
            raise DomainError("This print job is already approved; files can no longer be regenerated.", code="job_locked")
        job.status = "rendering"
        job.attempts += 1
        job.save(update_fields=["status", "attempts", "updated_at"])

    item = job.order_item
    document = item.design_version.document
    assets = _assets_for(document)
    report = run_preflight(document, assets, item.print_spec)
    job.preflight_report = report
    job.preflight_passed = report["passed"]
    if not report["passed"]:
        job.status = "preflight_failed"
        job.save()
        audit("printjob.preflight_failed", job, actor_type="system", changes={"errors": len(report["errors"])})
        return job

    partner = job.partner
    options = RenderOptions(
        dpi=partner.print_dpi if partner else int(item.print_spec.get("dpi", 300)),
        output_intent=partner.output_intent if partner else "rgb",
        icc_profile_path=partner.icc_profile_path if partner else "",
        title=f"{job.order.number}: {item.product_name}: {item.variant_name}",
        holidays=holidays_for(document),
    )
    try:
        pdf = render_document_pdf(document, assets, options)
    except (RenderError, OSError, ValueError) as exc:
        job.status = "render_failed"
        job.last_error = str(exc)[:500]
        job.save()
        logger.exception("Render failed for print job %s", job.pk)
        return job
    key = f"production/{job.order.number}/{item.pk}-{item.sku}.pdf"
    private_storage().save(key, pdf, "application/pdf")
    job.pdf_key = key
    job.pdf_size = len(pdf)
    job.pdf_generated_at = timezone.now()
    job.status = "rendered"
    job.last_error = ""
    job.save()
    audit("printjob.rendered", job, actor_type="system", changes={"bytes": len(pdf)})
    return job


def approve_job(job: PrintJob, user, request=None) -> PrintJob:
    if job.status != "rendered" or not job.pdf_key:
        raise DomainError("Generate and review the production PDF before approving.", code="not_rendered")
    job.status = "approved"
    job.approved_by = user
    job.approved_at = timezone.now()
    job.save()
    audit("printjob.approved", job, request=request)
    order = job.order
    if order.status == OrderStatus.DESIGN_VALIDATION and not order.print_jobs.exclude(status="approved").exists():
        transition(order, OrderStatus.READY_FOR_PRINTING, actor=user, actor_type="staff", note="All designs approved", request=request)
    return job


JOB_STATUS_FOR_ORDER = {
    "sent": OrderStatus.SENT_TO_PRINTER,
    "printing": OrderStatus.PRINTING,
    "printed": OrderStatus.QUALITY_CHECK,
}


def update_job(job: PrintJob, data: dict, user, request=None) -> PrintJob:
    allowed_flow = {"approved": {"sent"}, "sent": {"printing"}, "printing": {"printed"}, "printed": set()}
    new_status = data.get("status")
    if new_status and new_status != job.status:
        if new_status not in allowed_flow.get(job.status, set()):
            raise DomainError(f"Cannot move print job from {job.status} to {new_status}.", code="invalid_transition")
        job.status = new_status
        if new_status == "sent":
            job.sent_at = timezone.now()
    for field in ("qc_status", "qc_notes", "packaging_status", "production_cost"):
        if field in data:
            setattr(job, field, data[field])
    if "partner_id" in data:
        job.partner = FulfillmentPartner.objects.filter(pk=data["partner_id"]).first()
    job.save()
    audit("printjob.updated", job, request=request, changes={k: v for k, v in data.items()})

    order = Order.objects.get(pk=job.order_id)
    target = JOB_STATUS_FOR_ORDER.get(job.status) if new_status else None
    jobs = list(order.print_jobs.all())
    if target and all(j.status in _at_or_beyond(job.status) for j in jobs) and target in _next_statuses(order):
        transition(order, target, actor=user, actor_type="staff", note=f"Print jobs {job.status}", request=request)
    if "qc_status" in data and order.status == OrderStatus.QUALITY_CHECK:
        if all(j.qc_status == "passed" for j in jobs) and all(j.packaging_status == "packed" for j in jobs):
            transition(order, OrderStatus.PACKED, actor=user, actor_type="staff", note="QC passed and packed", request=request)
    elif "packaging_status" in data and order.status == OrderStatus.QUALITY_CHECK:
        if all(j.qc_status == "passed" and j.packaging_status == "packed" for j in jobs):
            transition(order, OrderStatus.PACKED, actor=user, actor_type="staff", note="QC passed and packed", request=request)
    return job


def _at_or_beyond(status: str) -> set[str]:
    order = ["approved", "sent", "printing", "printed"]
    return set(order[order.index(status):]) if status in order else {status}


def _next_statuses(order: Order) -> set[str]:
    from apps.orders.state_machine import TRANSITIONS

    return TRANSITIONS.get(order.status, set())
