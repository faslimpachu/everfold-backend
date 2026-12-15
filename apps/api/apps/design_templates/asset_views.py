"""Creative Assets Library API (design studio → Assets)."""
from __future__ import annotations

from django.db.models import Count, F, Q
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import StaffPermission, has_perm

from .models import CreativeAsset


class AssetSerializer(serializers.ModelSerializer):
    preview_url = serializers.SerializerMethodField()

    class Meta:
        model = CreativeAsset
        fields = ["key", "name", "description", "collection", "asset_type", "style", "tags", "colors", "compatibility", "data",
                  "preview_url", "is_featured", "version", "usage_count", "status", "updated_at"]

    def get_preview_url(self, obj):
        return obj.preview_image.url if obj.preview_image else None


class AssetPagination(PageNumberPagination):
    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 96


def _can_manage(request) -> bool:
    return has_perm(request.user, "templates.manage")


class AssetCollectionsView(APIView):
    """Collections with counts of published assets."""

    def get(self, request):
        counts = dict(CreativeAsset.objects.filter(status="published").values_list("collection").annotate(n=Count("id")))
        styles = sorted(set(CreativeAsset.objects.filter(status="published").exclude(style="").values_list("style", flat=True)))
        return Response({
            "collections": [{"key": k, "label": label, "count": counts.get(k, 0)} for k, label in CreativeAsset.COLLECTIONS],
            "styles": styles,
        })


class AssetListView(APIView):
    """
    GET ?collection=&q=&style=&type=&color=&featured=1&category=&keys=a,b&sort=featured|popular|new|name&page=&page_size=
    Published assets for everyone; staff with templates.manage may add ?status=all to see drafts/archived.
    """

    def get(self, request):
        p = request.query_params
        qs = CreativeAsset.objects.all()
        if not (p.get("status") == "all" and _can_manage(request)):
            qs = qs.filter(status="published")
        if p.get("collection"):
            qs = qs.filter(collection=p["collection"])
        if p.get("type"):
            qs = qs.filter(asset_type=p["type"])
        if p.get("style"):
            qs = qs.filter(style=p["style"])
        if p.get("featured") == "1":
            qs = qs.filter(is_featured=True)
        if p.get("keys"):
            qs = qs.filter(key__in=[k for k in p["keys"].split(",") if k][:96])
        if p.get("q"):
            term = p["q"].strip()[:60]
            qs = qs.filter(Q(name__icontains=term) | Q(description__icontains=term) | Q(style__icontains=term) | Q(tags__icontains=term) | Q(key__icontains=term))
        if p.get("color"):
            qs = qs.filter(colors__icontains=p["color"].upper()[:7])
        if p.get("category"):
            qs = qs.filter(Q(compatibility=[]) | Q(compatibility__icontains=p["category"][:40]))
        order = {"popular": ["-usage_count", "name"], "new": ["-created_at"], "name": ["name"]}.get(p.get("sort", ""), ["-is_featured", "sort_order", "name"])
        qs = qs.order_by(*order)
        pager = AssetPagination()
        page = pager.paginate_queryset(qs, request, view=self)
        return pager.get_paginated_response(AssetSerializer(page, many=True).data)


class AssetUsedView(APIView):
    """Record an insertion (drives the 'Popular' sort)."""

    permission_classes = [StaffPermission]
    required_permission = "templates.manage"

    def post(self, request, key):
        CreativeAsset.objects.filter(key=key).update(usage_count=F("usage_count") + 1)
        return Response(status=204)
