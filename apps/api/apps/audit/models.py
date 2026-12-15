from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    """Append-only record of sensitive actions (admin changes, payments, status moves)."""

    ACTOR_TYPES = [("staff", "Staff"), ("customer", "Customer"), ("system", "System"), ("webhook", "Webhook")]

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    actor_type = models.CharField(max_length=16, choices=ACTOR_TYPES, default="system")
    action = models.CharField(max_length=80, db_index=True)
    object_type = models.CharField(max_length=60, db_index=True)
    object_id = models.CharField(max_length=64, db_index=True)
    summary = models.CharField(max_length=255, blank=True)
    changes = models.JSONField(default=dict, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.pk and not kwargs.pop("_allow_update", False):
            raise RuntimeError("Audit log entries are immutable")
        super().save(*args, **kwargs)
