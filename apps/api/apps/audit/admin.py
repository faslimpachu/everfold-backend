"""
Django admin is a secondary, superuser-only tool (the main back office is the Next.js
admin dashboard). Register every project model read-mostly for emergency inspection.
"""
from django.apps import apps
from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "actor_type", "action", "object_type", "object_id", "summary")
    list_filter = ("actor_type", "object_type")
    search_fields = ("action", "object_id", "summary")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in apps.get_models():
    if model._meta.app_label in {"accounts", "cms", "catalog", "calendars", "design_templates", "designs", "shipping", "cart", "orders",
                                 "payments", "notifications", "fulfillment"} and not admin.site.is_registered(model):
        admin.site.register(model)
