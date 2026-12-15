from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product, ProductVariant

from .compat import templates_for_product_q
from .models import Template, TemplateCategory
from .serializers import TemplateCategorySerializer, TemplateDetailSerializer, TemplateListSerializer, TemplatePageSerializer


def sold_formats() -> list[str]:
    """Formats customers can buy right now (desk calendars at launch). Follows the catalogue, so adding a
    wall product later brings its templates back without a code change."""
    return list(ProductVariant.objects.filter(is_active=True, product__is_active=True, product__deleted_at__isnull=True,
                                              product__category__is_active=True).values_list("format_code", flat=True).distinct())


def format_codes_for(orientation: str) -> list[str]:
    """Format codes of one orientation: managed formats plus any legacy variant sizes still on sale."""
    from apps.catalog.models import ProductFormat

    codes = set(ProductFormat.objects.filter(orientation=orientation, is_archived=False).values_list("code", flat=True))
    for code, w, h in ProductVariant.objects.filter(is_active=True, format__isnull=True).values_list("format_code", "width_mm", "height_mm"):
        if (w > h) == (orientation == "landscape"):
            codes.add(code)
    return sorted(codes)


def public_templates():
    return Template.objects.filter(is_active=True, is_archived=False, category__is_active=True, current_version__isnull=False).select_related("category", "current_version")


class TemplateCategoryListView(generics.ListAPIView):
    serializer_class = TemplateCategorySerializer
    pagination_class = None
    queryset = TemplateCategory.objects.filter(is_active=True)


class TemplateListView(generics.ListAPIView):
    serializer_class = TemplateListSerializer
    pagination_class = None

    def get_queryset(self):
        qs = public_templates()
        p = self.request.query_params
        if p.get("product"):
            product = get_object_or_404(Product.objects.alive(), slug=p["product"], is_active=True)
            formats = list(product.variants.filter(is_active=True).values_list("format_code", flat=True))
            if p.get("variant"):
                formats = list(product.variants.filter(pk=p["variant"], is_active=True).values_list("format_code", flat=True))
            qs = qs.filter(format_code__in=formats).filter(templates_for_product_q(product)).distinct()
        if p.get("format"):
            qs = qs.filter(format_code=p["format"])
        if not p.get("product") and not p.get("format") and p.get("all") != "1":
            qs = qs.filter(format_code__in=sold_formats())
        if p.get("orientation") in ("portrait", "landscape"):
            qs = qs.filter(format_code__in=format_codes_for(p["orientation"]))
        if p.get("style"):
            qs = qs.filter(design_style=p["style"])
        if p.get("category"):
            qs = qs.filter(category__slug=p["category"])
        if p.get("featured") == "1":
            qs = qs.filter(is_featured=True)
        return qs[:200]


class TemplateDetailView(APIView):
    def get(self, request, slug):
        template = get_object_or_404(public_templates(), slug=slug)
        return Response(TemplateDetailSerializer(template).data)


class TemplatePageView(APIView):
    """Everything the storefront template page needs: info, gallery, compatible products, related designs."""

    def get(self, request, slug):
        template = get_object_or_404(public_templates().prefetch_related("images", "related"), slug=slug)
        return Response(TemplatePageSerializer(template, context={"public": public_templates()}).data)
