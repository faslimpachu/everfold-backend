"""Staff API for the Creative Design Studio (/api/v1/admin/studio/...)."""
from __future__ import annotations

from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.catalog.models import ProductVariant
from apps.design_templates.models import DesignResource
from common.exceptions import DomainError
from common.permissions import StaffPermission

from . import studio
from .models import Design
from .serializers import DesignDetailSerializer, DesignListSerializer
from .services import duplicate_design


def studio_designs():
    return Design.objects.alive().filter(Q(kind="studio") | Q(is_template_draft=True)).select_related("product", "variant", "user")


class _StudioView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "templates.manage"


class StudioDesignListCreateView(_StudioView):
    def get(self, request):
        qs = studio_designs()
        q = request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(title__icontains=q[:80])
        if request.query_params.get("category"):
            qs = qs.filter(category=request.query_params["category"])
        rows = DesignListSerializer(qs[:200], many=True).data
        return Response({"results": rows})

    def post(self, request):
        data = request.data
        document = data.get("document")
        if not isinstance(document, dict):
            raise DomainError("A starting document is required.", code="invalid")
        variant = get_object_or_404(ProductVariant, pk=data["variant_id"]) if data.get("variant_id") else None
        design = studio.create_studio_design(user=request.user, document=document, category=str(data.get("category") or "custom")[:40],
                                             title=str(data.get("title") or "Untitled design"), variant=variant)
        audit("studio.design_created", design, request=request, changes={"category": design.category})
        return Response(DesignDetailSerializer(design).data, status=status.HTTP_201_CREATED)


class StudioDesignActionView(_StudioView):
    def post(self, request, design_id, action):
        design = get_object_or_404(studio_designs(), public_id=design_id)
        if action == "duplicate":
            copy = duplicate_design(design, user=request.user, guest_key=None)
            return Response(DesignDetailSerializer(copy).data, status=status.HTTP_201_CREATED)
        if action == "export-pdf":
            url, report = studio.export_pdf(design)
            audit("studio.exported_pdf", design, request=request)
            return Response({"url": url, "warnings": report["warnings"], "errors": report["errors"]})
        if action == "publish":
            template, version = studio.publish_as_template(
                design, request.user,
                template_id=int(request.data["template_id"]) if request.data.get("template_id") else None,
                name=str(request.data.get("name") or design.title),
                category_slug=str(request.data.get("category") or design.category),
                product_ids=[int(p) for p in request.data.get("product_ids") or []],
                notes=str(request.data.get("notes", ""))[:255],
                make_current=bool(request.data.get("make_current", True)),
            )
            audit("studio.published", template, request=request, changes={"version": version.version, "design": str(design.public_id)})
            return Response({"template_id": template.pk, "template_slug": template.slug, "version": version.version}, status=status.HTTP_201_CREATED)
        if action == "delete":
            design.soft_delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        raise DomainError("Unknown action", code="not_found", status_code=404)

    def get(self, request, design_id, action):
        if action != "package":
            raise DomainError("Unknown action", code="not_found", status_code=404)
        design = get_object_or_404(studio_designs(), public_id=design_id)
        data = studio.export_package(design)
        resp = HttpResponse(data, content_type="application/zip")
        resp["Content-Disposition"] = f'attachment; filename="{slugify(design.title) or "design"}.zip"'
        return resp


class StudioImportView(_StudioView):
    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            raise DomainError("Choose a file to import.", code="invalid")
        try:
            w = float(request.data.get("width") or 210)
            h = float(request.data.get("height") or 297)
        except ValueError as exc:
            raise DomainError("Invalid size", code="invalid_size") from exc
        design = studio.import_design(upload, user=request.user, category=str(request.data.get("category") or "custom")[:40],
                                      title=str(request.data.get("title") or upload.name)[:120], page=studio.page_spec(w, h))
        audit("studio.imported", design, request=request, changes={"file": upload.name})
        return Response(DesignDetailSerializer(design).data, status=status.HTTP_201_CREATED)


class StudioResourcesView(APIView):
    """Active studio library resources (merged over built-in defaults by the editor)."""

    def get(self, request):
        out: dict[str, list] = {}
        for r in DesignResource.objects.filter(is_active=True):
            out.setdefault(r.kind, []).append({"key": r.key, "name": r.name, "category": r.category, "tags": r.tags, "builtin": r.is_builtin, **r.data})
        return Response(out)
