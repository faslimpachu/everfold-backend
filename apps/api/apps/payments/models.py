from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class Payment(TimeStampedModel):
    """One payment attempt for an order (a retried payment creates a new row)."""

    STATUSES = [
        ("created", "Created"), ("authorized", "Authorized"), ("captured", "Captured"), ("failed", "Failed"),
        ("refunded", "Refunded"), ("partially_refunded", "Partially refunded"), ("review", "Needs review"),
    ]
    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=20)
    provider_order_id = models.CharField(max_length=64, unique=True)
    provider_payment_id = models.CharField(max_length=64, null=True, blank=True, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(max_length=20, choices=STATUSES, default="created", db_index=True)
    method = models.CharField(max_length=30, blank=True)
    signature_verified = models.BooleanField(default=False)
    error_code = models.CharField(max_length=80, blank=True)
    error_description = models.CharField(max_length=255, blank=True)
    captured_at = models.DateTimeField(null=True, blank=True)
    refunded_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    """Audit trail of every payment signal (client verify, webhook, reconciliation)."""

    SOURCES = [("client_verify", "Client verification"), ("webhook", "Webhook"), ("reconcile", "Reconciliation"), ("api", "API call"), ("admin", "Admin")]
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    provider = models.CharField(max_length=20)
    event_id = models.CharField(max_length=100, unique=True)
    event_type = models.CharField(max_length=60)
    source = models.CharField(max_length=20, choices=SOURCES)
    signature_valid = models.BooleanField(default=False)
    payload = models.JSONField(default=dict)
    processed_at = models.DateTimeField(null=True, blank=True)
    processing_error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class Refund(TimeStampedModel):
    STATUSES = [("pending", "Pending"), ("processed", "Processed"), ("failed", "Failed")]
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    provider_refund_id = models.CharField(max_length=64, blank=True, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, choices=STATUSES, default="pending")
    reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
