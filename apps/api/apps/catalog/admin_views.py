"""Staff API for product formats: geometry is locked once a format is used, and used formats are archived, not deleted."""
from __future__ import annotations

from rest_framework import serializers

from apps.audit.services import audit
from common.admin_api import AdminModelViewSet, _snapshot

from .formats import geometry
from .models import ProductFormat

GEOMETRY_FIELDS = ("width_mm", "height_mm", "orientation", "bleed_mm", "binding_clearance_mm", "binding_position", "code")


def format_usage(fmt: ProductFormat) -> dict:
    from apps.design_templates.models import Template
    from apps.orders.models import OrderItem

    return {
        "variants": fmt.variants.count(),
        "published_templates": Template.objects.filter(format_code=fmt.code, is_active=True, is_archived=False).count(),
        "templates": Template.objects.filter(format_code=fmt.code).count(),
        "orders": OrderItem.objects.filter(variant_id_snapshot__in=list(fmt.variants.values_list("pk", flat=True))).count(),
    }


class ProductFormatAdminSerializer(serializers.ModelSerializer):
    usage = serializers.SerializerMethodField()
    pixels = serializers.SerializerMethodField()

    class Meta:
        model = ProductFormat
        fields = "__all__"

    def get_usage(self, obj):
        return format_usage(obj) if obj.pk else {}

    def get_pixels(self, obj):
        g = geometry(obj.page_spec())
        return {"trim": g["trimPx"], "bleed": g["bleedPx"]}

    def validate(self, attrs):
        inst = self.instance
        merged = {f: attrs.get(f, getattr(inst, f, None)) for f in ("width_mm", "height_mm", "orientation")}
        w, h, o = merged["width_mm"], merged["height_mm"], merged["orientation"]
        if w and h and o:
            if o == "portrait" and w > h:
                raise serializers.ValidationError({"orientation": "A portrait format must be taller than it is wide."})
            if o == "landscape" and w < h:
                raise serializers.ValidationError({"orientation": "A landscape format must be wider than it is tall."})
        safe = attrs.get("safe_margin_mm", getattr(inst, "safe_margin_mm", None))
        if safe is not None and w and h and safe * 2 >= min(w, h):
            raise serializers.ValidationError({"safe_margin_mm": "Safe margin is too large for this page."})
        if inst is not None:
            changed = [f for f in GEOMETRY_FIELDS if f in attrs and attrs[f] != getattr(inst, f)]
            usage = format_usage(inst)
            if changed and (usage["published_templates"] or usage["orders"]):
                raise serializers.ValidationError({
                    changed[0]: "This format is used by published templates or orders, so its size can't change. "
                                "Create a new format (e.g. a new version) and archive this one instead."})
        return attrs


class ProductFormatAdminViewSet(AdminModelViewSet):
    queryset = ProductFormat.objects.all().order_by("sort_order", "name")
    serializer_class = ProductFormatAdminSerializer
    required_permission = "products.manage"
    read_permission = "products.manage"
    search_fields = ["name", "code", "slug"]
    filterset_keys = ["orientation", "is_active", "is_published", "is_archived"]

    def perform_update(self, serializer):
        super().perform_update(serializer)
        # keep linked variants' geometry in step (only reachable when the format is not yet locked)
        for v in serializer.instance.variants.all():
            v.save()

    def perform_destroy(self, instance):
        usage = format_usage(instance)
        if any(usage.values()):
            # referenced: archive instead of deleting, so past orders and designs keep their data
            instance.is_archived, instance.is_active, instance.is_published = True, False, False
            instance.save(update_fields=["is_archived", "is_active", "is_published", "updated_at"])
            audit("productformat.archived", instance, request=self.request, changes=usage)
            return
        audit("productformat.deleted", instance, request=self.request, changes=_snapshot(instance))
        instance.delete()
