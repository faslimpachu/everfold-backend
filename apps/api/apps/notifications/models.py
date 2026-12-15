from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel

TEMPLATE_CODES = [
    ("order_confirmation", "Order confirmation"),
    ("payment_confirmation", "Payment confirmation"),
    ("production_started", "Production started"),
    ("order_dispatched", "Order dispatched"),
    ("out_for_delivery", "Out for delivery"),
    ("order_delivered", "Order delivered"),
    ("order_cancelled", "Order cancelled"),
    ("refund_update", "Refund update"),
]
CHANNELS = [("email", "Email"), ("whatsapp", "WhatsApp")]


class NotificationTemplate(TimeStampedModel):
    code = models.CharField(max_length=40, choices=TEMPLATE_CODES)
    channel = models.CharField(max_length=12, choices=CHANNELS)
    name = models.CharField(max_length=120)
    subject = models.CharField(max_length=200, blank=True, help_text="Email subject (Django template syntax)")
    body_text = models.TextField(help_text="Plain-text body (Django template syntax)")
    body_html = models.TextField(blank=True, help_text="Email HTML body (Django template syntax)")
    whatsapp_template_name = models.CharField(max_length=120, blank=True, help_text="Approved WhatsApp template name")
    whatsapp_language = models.CharField(max_length=10, default="en")
    whatsapp_params = models.JSONField(default=list, blank=True, help_text="Ordered context keys for template body parameters")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["code", "channel"], name="unique_template_per_channel")]


class Notification(TimeStampedModel):
    STATUSES = [("pending", "Pending"), ("sent", "Sent"), ("delivered", "Delivered"), ("failed", "Failed"), ("skipped", "Skipped")]
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, null=True, blank=True, related_name="notifications")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    template_code = models.CharField(max_length=40, choices=TEMPLATE_CODES)
    channel = models.CharField(max_length=12, choices=CHANNELS)
    recipient = models.CharField(max_length=255)
    status = models.CharField(max_length=12, choices=STATUSES, default="pending", db_index=True)
    provider = models.CharField(max_length=30, blank=True)
    provider_message_id = models.CharField(max_length=120, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=120, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class OutboxEvent(models.Model):
    """
    Transactional outbox: written in the same DB transaction as the business change, then
    processed by Celery (on commit, plus a periodic sweep) so post-payment work is never lost.
    """

    STATUSES = [("pending", "Pending"), ("processed", "Processed"), ("failed", "Failed")]
    event_type = models.CharField(max_length=60)
    aggregate_type = models.CharField(max_length=40)
    aggregate_id = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=12, choices=STATUSES, default="pending", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
