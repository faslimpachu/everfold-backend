"""Reusable building blocks for the staff (admin dashboard) API."""
from __future__ import annotations

from django.db import models as dj_models
from django.forms.models import model_to_dict
from rest_framework import filters, serializers, viewsets

from apps.audit.services import audit

from .permissions import StaffPermission


def _snapshot(instance) -> dict:
    try:
        return {k: v for k, v in model_to_dict(instance).items() if not hasattr(v, "read")}
    except Exception:  # noqa: BLE001
        return {}


class AdminModelViewSet(viewsets.ModelViewSet):
    """
    CRUD for staff with role-based permission and audit logging.
    Subclasses set `required_permission` (write) and optionally `read_permission`.
    """

    permission_classes = [StaffPermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields: list[str] = []
    ordering_fields = "__all__"

    def get_queryset(self):
        qs = super().get_queryset()
        for key, value in self.request.query_params.items():
            if key in getattr(self, "filterset_keys", []):
                qs = qs.filter(**{key: value})
        return qs

    def perform_create(self, serializer):
        obj = serializer.save()
        audit(f"{obj._meta.model_name}.created", obj, request=self.request, changes=_snapshot(obj))

    def _clear_requested_files(self, obj) -> None:
        """`<field>__clear=1` removes an optional image/file (the admin form's "Remove image")."""
        cleared = []
        for field in obj._meta.get_fields():
            if isinstance(field, dj_models.FileField) and field.blank and str(self.request.data.get(f"{field.name}__clear", "")).lower() in ("1", "true"):
                setattr(obj, field.name, "")
                cleared.append(field.name)
        if cleared:
            obj.save(update_fields=cleared + (["updated_at"] if hasattr(obj, "updated_at") else []))

    def perform_update(self, serializer):
        before = _snapshot(serializer.instance)
        obj = serializer.save()
        self._clear_requested_files(obj)
        after = _snapshot(obj)
        audit(f"{obj._meta.model_name}.updated", obj, request=self.request,
              changes={k: {"from": before.get(k), "to": v} for k, v in after.items() if before.get(k) != v})

    def perform_destroy(self, instance):
        audit(f"{instance._meta.model_name}.deleted", instance, request=self.request, changes=_snapshot(instance))
        if hasattr(instance, "soft_delete"):
            instance.soft_delete()
        else:
            instance.delete()


def admin_viewset(model, *, permission: str, read_permission: str | None = None, search: list[str] | None = None,
                  filters_: list[str] | None = None, exclude: list[str] | None = None, read_only: list[str] | None = None,
                  queryset=None, ordering: list[str] | None = None) -> type[AdminModelViewSet]:
    meta_attrs = {"model": model}
    if exclude:
        meta_attrs["exclude"] = exclude
    else:
        meta_attrs["fields"] = "__all__"
    if read_only:
        meta_attrs["read_only_fields"] = read_only
    serializer_cls = type(f"{model.__name__}AdminSerializer", (serializers.ModelSerializer,), {"Meta": type("Meta", (), meta_attrs)})
    qs = queryset if queryset is not None else model.objects.all()
    if ordering:
        qs = qs.order_by(*ordering)
    return type(
        f"{model.__name__}AdminViewSet",
        (AdminModelViewSet,),
        {
            "queryset": qs,
            "serializer_class": serializer_cls,
            "required_permission": permission,
            "read_permission": read_permission or permission,
            "search_fields": search or [],
            "filterset_keys": filters_ or [],
        },
    )
