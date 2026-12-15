from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class FulfillmentPartner(TimeStampedModel):
    """A printing partner. Print geometry overrides and colour handling are per partner."""

    INTEGRATIONS = [("manual", "Manual (download & send files)")]
    name = models.CharField(max_length=120)
    contact_name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    integration = models.CharField(max_length=20, choices=INTEGRATIONS, default="manual")
    print_dpi = models.PositiveIntegerField(default=300)
    bleed_mm_override = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    icc_profile_path = models.CharField(max_length=255, blank=True, help_text="Server path to the partner's ICC output profile (optional)")
    output_intent = models.CharField(max_length=10, choices=[("rgb", "sRGB"), ("cmyk", "CMYK via ICC")], default="rgb")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.name


class PrintJob(TimeStampedModel):
    STATUSES = [
        ("queued", "Queued"),
        ("rendering", "Rendering"),
        ("preflight_failed", "Preflight failed"),
        ("render_failed", "Render failed"),
        ("rendered", "PDF ready for review"),
        ("approved", "Approved"),
        ("sent", "Sent to partner"),
        ("printing", "Printing"),
        ("printed", "Printed"),
    ]
    QC = [("pending", "Pending"), ("passed", "Passed"), ("failed", "Failed")]
    PACKAGING = [("pending", "Pending"), ("packed", "Packed")]

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="print_jobs")
    order_item = models.ForeignKey("orders.OrderItem", on_delete=models.CASCADE, related_name="print_jobs")
    partner = models.ForeignKey(FulfillmentPartner, on_delete=models.SET_NULL, null=True, blank=True, related_name="jobs")
    status = models.CharField(max_length=20, choices=STATUSES, default="queued", db_index=True)
    pdf_key = models.CharField(max_length=255, blank=True)
    pdf_size = models.PositiveBigIntegerField(default=0)
    pdf_generated_at = models.DateTimeField(null=True, blank=True)
    preflight_report = models.JSONField(default=dict, blank=True)
    preflight_passed = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    qc_status = models.CharField(max_length=10, choices=QC, default="pending")
    qc_notes = models.TextField(blank=True)
    packaging_status = models.CharField(max_length=10, choices=PACKAGING, default="pending")
    production_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]
