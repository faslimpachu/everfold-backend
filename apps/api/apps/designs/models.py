from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from common.models import SoftDeleteModel, TimeStampedModel


class Design(TimeStampedModel, SoftDeleteModel):
    """
    A customer's design. The structured JSON document is the source of truth, never a
    flattened image. `revision` increments on every successful save and is used for
    optimistic concurrency (stale writes get HTTP 409).
    """

    STATUSES = [("draft", "Draft"), ("in_cart", "In cart"), ("ordered", "Ordered"), ("archived", "Archived")]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="designs")
    guest_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    title = models.CharField(max_length=120, default="My 2027 Calendar")
    KINDS = [("customer", "Customer design"), ("studio", "Studio design")]
    kind = models.CharField(max_length=10, choices=KINDS, default="customer", db_index=True)
    category = models.CharField(max_length=40, default="calendar", db_index=True)
    # Customer/calendar designs are bound to a product variant; free-form studio designs may not be.
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="+", null=True, blank=True)
    template_version = models.ForeignKey("design_templates.TemplateVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    document = models.JSONField()
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=16, choices=STATUSES, default="draft")
    is_template_draft = models.BooleanField(default=False, help_text="Staff design being authored as a template")
    thumbnail_key = models.CharField(max_length=255, blank=True)
    last_autosaved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "-updated_at"]), models.Index(fields=["guest_key", "-updated_at"])]

    def __str__(self) -> str:
        return f"{self.title} ({self.public_id})"


class DesignVersion(models.Model):
    REASONS = [("manual", "Manual save"), ("checkpoint", "Autosave checkpoint"), ("order", "Ordered"), ("restore", "Before restore"), ("cart", "Added to cart")]
    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    revision = models.PositiveIntegerField()
    document = models.JSONField()
    reason = models.CharField(max_length=16, choices=REASONS, default="manual")
    label = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["design", "version"], name="unique_design_version")]


class DesignAsset(TimeStampedModel, SoftDeleteModel):
    """
    An uploaded customer photo. The original is stored untouched in PRIVATE storage for
    printing; a compressed editor copy and a thumbnail are derived for the browser.
    """

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="assets")
    guest_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    original_key = models.CharField(max_length=255)
    editor_key = models.CharField(max_length=255)
    thumb_key = models.CharField(max_length=255)
    original_filename = models.CharField(max_length=255, blank=True)
    mime_type = models.CharField(max_length=40)
    size_bytes = models.PositiveBigIntegerField()
    width = models.PositiveIntegerField(help_text="Pixels after EXIF orientation")
    height = models.PositiveIntegerField()
    editor_width = models.PositiveIntegerField()
    editor_height = models.PositiveIntegerField()
    checksum = models.CharField(max_length=64, db_index=True)
    rights_confirmed = models.BooleanField(default=False)
    used_in_order = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]


class DesignPage(models.Model):
    """Per-page preview thumbnail (rendered by the client preview renderer, display only)."""

    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="page_previews")
    page_index = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10)
    month = models.PositiveSmallIntegerField(null=True, blank=True)
    thumbnail_key = models.CharField(max_length=255)
    revision = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["page_index"]
        constraints = [models.UniqueConstraint(fields=["design", "page_index"], name="unique_design_page")]


class PersonalEvent(models.Model):
    """Normalised copy of the events in a design document (synced on save)."""

    design = models.ForeignKey(Design, on_delete=models.CASCADE, related_name="events")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="personal_events")
    event_id = models.CharField(max_length=64)
    title = models.CharField(max_length=60)
    date = models.DateField()
    description = models.CharField(max_length=200, blank=True)
    kind = models.CharField(max_length=20)
    recurring = models.BooleanField(default=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["design", "event_id"], name="unique_event_in_design")]
