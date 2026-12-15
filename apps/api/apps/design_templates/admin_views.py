from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import audit
from apps.designs.models import Design
from common.admin_api import AdminModelViewSet
from common.exceptions import DomainError

from .models import Template, TemplateVersion
from .serializers import TemplateVersionSerializer
from .services import publish_version


class TemplateAdminSerializer(serializers.ModelSerializer):
    current_version_number = serializers.IntegerField(source="current_version.version", read_only=True, default=None)
    category_name = serializers.CharField(source="category.name", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    usage_count = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    printed_as = serializers.SerializerMethodField()

    def get_printed_as(self, obj):
        """Products customers can order this design as (empty = not sellable: check category and format)."""
        from .compat import compatible_products

        return list(compatible_products(obj).values_list("name", flat=True))

    def get_created_by_name(self, obj):
        return (obj.created_by.full_name or obj.created_by.phone) if obj.created_by_id else "System"

    def get_usage_count(self, obj):
        from apps.designs.models import Design

        return Design.objects.filter(template_version__template=obj, kind="customer").count()

    def get_status(self, obj):
        return "archived" if obj.is_archived else ("published" if obj.is_active and obj.current_version_id else "draft")

    class Meta:
        model = Template
        fields = ["id", "name", "slug", "category", "category_name", "description", "format_code", "products", "preview_image", "tags", "is_active",
                  "is_featured", "is_archived", "design_category", "status", "usage_count", "created_by_name", "sort_order", "current_version",
                  "current_version_number", "printed_as", "created_at", "updated_at", "design_style", "overview", "features", "related", "seo_title",
                  "seo_description"]
        read_only_fields = ["current_version"]


class TemplateAdminViewSet(AdminModelViewSet):
    queryset = Template.objects.select_related("category", "current_version").prefetch_related("products", "related")
    serializer_class = TemplateAdminSerializer
    required_permission = "templates.manage"
    search_fields = ["name", "slug", "format_code"]
    filterset_keys = ["format_code", "category", "is_active", "is_archived"]

    def get_queryset(self):
        qs = super().get_queryset()
        status = self.request.query_params.get("status")
        if status == "archived":
            qs = qs.filter(is_archived=True)
        elif status == "published":
            qs = qs.filter(is_archived=False, is_active=True, current_version__isnull=False)
        elif status == "draft":
            qs = qs.filter(is_archived=False).exclude(is_active=True, current_version__isnull=False)
        return qs

    BULK_ACTIONS = {
        "publish": {"is_active": True, "is_archived": False},
        "unpublish": {"is_active": False},
        "archive": {"is_active": False, "is_archived": True},
        "restore": {"is_archived": False},
        "feature": {"is_featured": True},
        "unfeature": {"is_featured": False},
    }

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """Apply one reversible action to many templates (publish, unpublish, archive, restore, feature, unfeature)."""
        name = str(request.data.get("action", ""))
        ids = [int(i) for i in request.data.get("ids", []) if str(i).isdigit()][:1000]
        if name not in self.BULK_ACTIONS or not ids:
            raise DomainError("Choose templates and a valid action.", code="invalid")
        qs = Template.objects.filter(pk__in=ids)
        if name == "publish":
            skipped = list(qs.filter(current_version__isnull=True).values_list("slug", flat=True))
            qs = qs.exclude(current_version__isnull=True)
        else:
            skipped = []
        count = qs.update(**self.BULK_ACTIONS[name])
        from apps.cms.revalidation import request_storefront_revalidation

        request_storefront_revalidation()  # bulk update() skips the save signal that normally does this
        audit(f"template.bulk_{name}", None, request=request, summary=f"{name} {count} templates", changes={"ids": ids, "skipped": skipped})
        return Response({"updated": count, "skipped": skipped})

    @action(detail=True, methods=["get", "post"])
    def versions(self, request, pk=None):
        template = self.get_object()
        if request.method == "GET":
            data = TemplateVersionSerializer(template.versions.all(), many=True).data
            for row in data:
                row["is_current"] = row["id"] == template.current_version_id
            return Response({"results": data})
        document = request.data.get("document")
        design_id = request.data.get("design_id")
        if design_id:
            design = get_object_or_404(Design.objects.alive(), public_id=design_id, user=request.user)
            document = design.document
        if not isinstance(document, dict):
            raise DomainError("Provide a document or a design to publish.", code="invalid")
        try:
            version = publish_version(template, document, user=request.user, notes=str(request.data.get("notes", "")),
                                      make_current=bool(request.data.get("make_current", True)))
        except ValueError as exc:
            raise DomainError(str(exc), code="format_mismatch") from exc
        audit("template.version_published", template, request=request, changes={"version": version.version})
        return Response(TemplateVersionSerializer(version).data, status=201)

    @action(detail=True, methods=["post"], url_path="set-current")
    def set_current(self, request, pk=None):
        template = self.get_object()
        version = get_object_or_404(TemplateVersion, template=template, pk=request.data.get("version_id"))
        template.current_version = version
        template.save(update_fields=["current_version", "updated_at"])
        audit("template.version_activated", template, request=request, changes={"version": version.version})
        return Response(self.get_serializer(template).data)

    @action(detail=True, methods=["get"], url_path=r"versions/(?P<version_id>\d+)")
    def version_document(self, request, pk=None, version_id=None):
        version = get_object_or_404(TemplateVersion, template_id=pk, pk=version_id)
        return Response({**TemplateVersionSerializer(version).data, "document": version.document})

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        import uuid

        src = self.get_object()
        copy = Template.objects.create(name=f"{src.name} (copy)", slug=f"{src.slug}-copy-{uuid.uuid4().hex[:5]}", category=src.category,
                                       description=src.description, format_code=src.format_code, design_category=src.design_category,
                                       tags=src.tags, is_active=False, created_by=request.user)
        copy.products.set(src.products.all())
        if src.current_version:
            publish_version(copy, src.current_version.document, user=request.user, notes=f"Duplicated from {src.slug}")
        audit("template.duplicated", copy, request=request, changes={"from": src.slug})
        return Response(self.get_serializer(copy).data, status=201)

    @action(detail=True, methods=["post"], url_path="edit-design")
    def edit_design(self, request, pk=None):
        """Create a staff-owned design from a template version so it can be edited in the studio and republished."""
        from apps.catalog.models import ProductVariant
        from apps.designs.services import create_design

        template = self.get_object()
        version = template.current_version
        if version is None:
            raise DomainError("Template has no version yet.", code="no_version")
        variant = ProductVariant.objects.filter(format_code=template.format_code, is_active=True, product__is_active=True).first()
        if variant is None:
            raise DomainError("No active product variant uses this format.", code="no_variant")
        design = create_design(variant=variant, user=request.user, guest_key=None, template_version=version, title=f"[Template] {template.name}")
        Design.objects.filter(pk=design.pk).update(is_template_draft=True)
        return Response({"design_id": str(design.public_id)})
