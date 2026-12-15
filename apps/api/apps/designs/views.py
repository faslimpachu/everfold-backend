from __future__ import annotations

import io

from django.db import transaction
from django.shortcuts import get_object_or_404
from PIL import Image, UnidentifiedImageError
from rest_framework import status
from rest_framework.response import Response
from common.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.catalog.models import ProductVariant
from apps.design_templates.models import Template, TemplateVersion
from common.exceptions import DomainError
from common.ownership import owner_q, require_owner_identity
from common.storage import private_storage

from . import services
from .assets import asset_payload, delete_asset_files, ingest_upload
from .models import Design, DesignAsset, DesignPage
from .serializers import (
    AssetUploadSerializer,
    DesignCreateSerializer,
    DesignDetailSerializer,
    DesignListSerializer,
    DesignSaveSerializer,
    DesignVersionSerializer,
)
from .validation import check_complete


def _owner(request):
    user = request.user if request.user.is_authenticated else None
    return user, (None if user else request.ensure_guest_key())


def get_owned_design(request, design_id) -> Design:
    from django.db.models import Q

    from common.permissions import has_perm

    cond = owner_q(request)
    if has_perm(request.user, "templates.manage"):
        cond |= Q(kind="studio") | Q(is_template_draft=True)
    return get_object_or_404(Design.objects.alive().select_related("product", "variant").filter(cond), public_id=design_id)


class DesignListCreateView(APIView):
    def get(self, request):
        designs = Design.objects.alive().select_related("product", "variant").filter(owner_q(request), is_template_draft=False, kind="customer")[:100]
        return Response({"results": DesignListSerializer(designs, many=True).data})

    def post(self, request):
        s = DesignCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data
        variant = get_object_or_404(ProductVariant.objects.select_related("product"), pk=data["variant_id"])
        template_version = None
        if data.get("template_version_id"):
            template_version = get_object_or_404(TemplateVersion.objects.select_related("template"), pk=data["template_version_id"], template__is_active=True)
        elif data.get("template_slug"):
            template = get_object_or_404(Template, slug=data["template_slug"], is_active=True)
            template_version = template.current_version
            if template_version is None:
                raise DomainError("This template is not published yet.", code="template_unavailable")
        user, guest_key = _owner(request)
        design = services.create_design(
            variant=variant, user=user, guest_key=guest_key, template_version=template_version, document=data.get("document"), title=data.get("title")
        )
        return Response(DesignDetailSerializer(design).data, status=status.HTTP_201_CREATED)


class DesignDetailView(APIView):
    def get(self, request, design_id):
        return Response(DesignDetailSerializer(get_owned_design(request, design_id)).data)

    def put(self, request, design_id):
        design = get_owned_design(request, design_id)
        s = DesignSaveSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user, guest_key = (request.user, None) if request.user.is_authenticated else (None, request.guest_key)
        design = services.save_design(design, s.validated_data["document"], s.validated_data["base_revision"], user=user, guest_key=guest_key,
                                      title=s.validated_data.get("title"))
        return Response({"id": str(design.public_id), "revision": design.revision, "updatedAt": design.updated_at.isoformat()})

    def delete(self, request, design_id):
        design = get_owned_design(request, design_id)
        from apps.cart.models import CartItem

        CartItem.objects.filter(design=design).delete()
        design.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class DesignDuplicateView(APIView):
    def post(self, request, design_id):
        design = get_owned_design(request, design_id)
        user, guest_key = _owner(request)
        copy = services.duplicate_design(design, user=user, guest_key=guest_key)
        return Response(DesignDetailSerializer(copy).data, status=status.HTTP_201_CREATED)


class DesignVersionsView(APIView):
    def get(self, request, design_id):
        design = get_owned_design(request, design_id)
        return Response({"results": DesignVersionSerializer(design.versions.all()[:50], many=True).data})

    def post(self, request, design_id):
        design = get_owned_design(request, design_id)
        version = services.create_version(design, "manual", str(request.data.get("label", ""))[:80])
        return Response(DesignVersionSerializer(version).data, status=status.HTTP_201_CREATED)


class DesignRestoreView(APIView):
    def post(self, request, design_id, version):
        design = get_owned_design(request, design_id)
        base = int(request.data.get("base_revision") or 0)
        design = services.restore_version(design, version, base)
        return Response(DesignDetailSerializer(design).data)


class DesignCheckView(APIView):
    """Completeness check used before add-to-cart."""

    def get(self, request, design_id):
        design = get_owned_design(request, design_id)
        return Response({"problems": check_complete(design.document)})


class DesignPreviewsView(APIView):
    """Upload client-rendered page thumbnails (display only; never used for print)."""

    MAX_BYTES = 1_500_000

    def post(self, request, design_id):
        design = get_owned_design(request, design_id)
        revision = int(request.data.get("revision") or design.revision)
        storage = private_storage()
        saved = []
        pages = design.document.get("pages", [])
        for key, file in request.FILES.items():
            if not key.startswith("page_"):
                continue
            try:
                index = int(key.split("_", 1)[1])
            except ValueError:
                continue
            if index < 0 or index >= len(pages) or file.size > self.MAX_BYTES:
                continue
            data = file.read()
            try:
                img = Image.open(io.BytesIO(data))
                img.verify()
                if img.format not in ("PNG", "JPEG", "WEBP") or max(img.size) > 1600:
                    continue
            except (UnidentifiedImageError, OSError, SyntaxError):
                continue
            ext = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[img.format]
            storage_key = f"previews/{design.public_id}/page-{index}.{ext}"
            storage.save(storage_key, data, f"image/{'jpeg' if ext == 'jpg' else ext}")
            page = pages[index]
            DesignPage.objects.update_or_create(
                design=design, page_index=index,
                defaults={"kind": page.get("kind", "month"), "month": page.get("month"), "thumbnail_key": storage_key, "revision": revision},
            )
            if index == 0:
                Design.objects.filter(pk=design.pk).update(thumbnail_key=storage_key)
            saved.append(index)
        return Response({"saved": saved})


class AssetListCreateView(APIView):
    throttle_scope = "uploads"

    def get_throttles(self):
        if self.request.method == "POST":
            return [*super().get_throttles(), ScopedRateThrottle()]
        return super().get_throttles()

    def get(self, request):
        assets = DesignAsset.objects.alive().filter(owner_q(request))[:300]
        return Response({"results": [asset_payload(a) for a in assets]})

    def post(self, request):
        s = AssetUploadSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user, guest_key = _owner(request)
        asset = ingest_upload(s.validated_data["file"], user=user, guest_key=guest_key, rights_confirmed=s.validated_data["rights_confirmed"])
        return Response(asset_payload(asset), status=status.HTTP_201_CREATED)


class AssetDetailView(APIView):
    def delete(self, request, asset_id):
        require_owner_identity(request)
        asset = get_object_or_404(DesignAsset.objects.alive().filter(owner_q(request)), public_id=asset_id)
        with transaction.atomic():
            asset.soft_delete()
            if not asset.used_in_order:
                transaction.on_commit(lambda: delete_asset_files(asset))
        return Response(status=status.HTTP_204_NO_CONTENT)
