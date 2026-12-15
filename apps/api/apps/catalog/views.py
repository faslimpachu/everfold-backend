from __future__ import annotations

from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Product, ProductCategory, ProductFormat, ProductImage, ProductVariant, Review
from .serializers import CategorySerializer, ProductDetailSerializer, ProductFormatSerializer, ProductListSerializer, ReviewSerializer


def public_products():
    return (
        Product.objects.alive()
        .filter(is_active=True, category__is_active=True, category__is_archived=False)
        .select_related("category")
        .prefetch_related(
            Prefetch("images", queryset=ProductImage.objects.order_by("sort_order", "id")),
            Prefetch("variants", queryset=ProductVariant.objects.order_by("sort_order", "price")),
            "addons",
            "collections",
        )
        .select_related("preview_template__current_version")
    )


class FormatListView(generics.ListAPIView):
    """Published formats customers can choose (A5 Portrait, A5 Landscape at launch)."""

    serializer_class = ProductFormatSerializer
    pagination_class = None
    queryset = ProductFormat.objects.filter(is_active=True, is_published=True, is_archived=False)


class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    pagination_class = None
    queryset = ProductCategory.objects.filter(is_active=True, is_archived=False)


class CategoryDetailView(generics.RetrieveAPIView):
    serializer_class = CategorySerializer
    lookup_field = "slug"
    queryset = ProductCategory.objects.filter(is_active=True, is_archived=False)


class ProductListView(generics.ListAPIView):
    serializer_class = ProductListSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.query_params.get("orientation") in ("portrait", "landscape"):
            ctx["orientation"] = self.request.query_params["orientation"]
        return ctx

    def get_queryset(self):
        qs = public_products()
        p = self.request.query_params
        if p.get("category"):
            # primary collection or any additional collection assignment
            qs = qs.filter(Q(category__slug=p["category"]) | Q(collections__slug=p["category"], collections__is_active=True)).distinct()
        if p.get("type"):
            qs = qs.filter(product_type__in=p["type"].split(","))
        if p.get("featured") == "1":
            qs = qs.filter(is_featured=True)
        if p.get("bestseller") == "1":
            qs = qs.filter(is_bestseller=True)
        if p.get("gift") == "1":
            qs = qs.filter(is_gift_pick=True)
        if p.get("orientation") in ("portrait", "landscape"):
            # only products that can actually be bought in that orientation
            land = p["orientation"] == "landscape"
            ids = [v.product_id for v in ProductVariant.objects.filter(is_active=True).only("product_id", "width_mm", "height_mm")
                   if (v.width_mm > v.height_mm) == land]
            qs = qs.filter(pk__in=ids)
        if p.get("q"):
            q = p["q"][:80]
            qs = qs.filter(Q(name__icontains=q) | Q(tagline__icontains=q) | Q(description__icontains=q))
        return qs


class ProductDetailView(APIView):
    def get(self, request, slug):
        product = get_object_or_404(public_products(), slug=slug)
        return Response(ProductDetailSerializer(product).data)


class ProductReviewsView(generics.ListAPIView):
    serializer_class = ReviewSerializer

    def get_queryset(self):
        return Review.objects.filter(product__slug=self.kwargs["slug"], is_approved=True)
