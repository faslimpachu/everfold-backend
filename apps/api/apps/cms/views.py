from __future__ import annotations

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from common.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.catalog.serializers import CategorySerializer, ProductListSerializer
from apps.catalog.views import public_products
from apps.catalog.models import ProductCategory
from apps.design_templates.serializers import TemplateListSerializer
from apps.design_templates.views import public_templates, sold_formats

from .models import FAQ, Banner, CMSPage, HomepageSection, SiteSettings, Testimonial
from .serializers import (
    BannerSerializer,
    CMSPageSerializer,
    ContactSerializer,
    FAQSerializer,
    HomepageSectionSerializer,
    NewsletterSerializer,
    SiteSettingsSerializer,
    TestimonialSerializer,
)


def active_banners(placement: str | None = None):
    now = timezone.now()
    qs = Banner.objects.filter(is_active=True).filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now)).filter(Q(ends_at__isnull=True) | Q(ends_at__gte=now))
    return qs.filter(placement=placement) if placement else qs


def _home_format() -> str:
    """One sold format for homepage design cards (the same design exists in several sizes)."""
    formats = sold_formats()
    return "DESK" if "DESK" in formats else (formats[0] if formats else "A4P")


class SiteView(APIView):
    def get(self, request):
        data = SiteSettingsSerializer(SiteSettings.load()).data
        data["announcements"] = BannerSerializer(active_banners("announcement"), many=True).data
        data["listing_banners"] = BannerSerializer(active_banners("listing"), many=True).data
        data["categories"] = CategorySerializer(ProductCategory.objects.filter(is_active=True), many=True).data
        from django.conf import settings

        data["notification_channels"] = list(settings.NOTIFICATION_CHANNELS)
        data["whatsapp_updates_required"] = settings.WHATSAPP_UPDATES_REQUIRED
        data["login_methods"] = [m for m in settings.CUSTOMER_LOGIN_METHODS if m != "google" or settings.GOOGLE_LOGIN_ENABLED]
        data["google_client_id"] = settings.GOOGLE_CLIENT_ID if settings.GOOGLE_LOGIN_ENABLED else ""
        return Response(data)


class HomeView(APIView):
    def get(self, request):
        products = public_products()
        return Response({
            "sections": HomepageSectionSerializer(HomepageSection.objects.filter(is_active=True), many=True).data,
            "banners": BannerSerializer(active_banners("home"), many=True).data,
            "featured_products": ProductListSerializer(products.filter(is_featured=True)[:8], many=True).data,
            "bestsellers": ProductListSerializer(products.filter(is_bestseller=True)[:8], many=True).data,
            "gift_picks": ProductListSerializer(products.filter(is_gift_pick=True)[:8], many=True).data,
            "featured_templates": TemplateListSerializer(public_templates().filter(is_featured=True, format_code=_home_format())[:8], many=True).data,
            "testimonials": TestimonialSerializer(Testimonial.objects.filter(is_active=True)[:9], many=True).data,
            "faqs": FAQSerializer(FAQ.objects.filter(is_active=True, show_on_home=True)[:8], many=True).data,
        })


class PageView(APIView):
    def get(self, request, slug):
        return Response(CMSPageSerializer(get_object_or_404(CMSPage, slug=slug, is_published=True)).data)


class PageListView(APIView):
    """Published CMS pages (slug + last update), used by the storefront sitemap."""

    def get(self, request):
        return Response(list(CMSPage.objects.filter(is_published=True).order_by("slug").values("slug", "updated_at")))


class FAQListView(APIView):
    def get(self, request):
        return Response({"results": FAQSerializer(FAQ.objects.filter(is_active=True), many=True).data})


class NewsletterView(APIView):
    throttle_scope = "contact"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = NewsletterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save()
        return Response({"subscribed": True}, status=status.HTTP_201_CREATED)


class ContactView(APIView):
    throttle_scope = "contact"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = ContactSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if s.validated_data.pop("website", ""):
            return Response({"received": True}, status=status.HTTP_201_CREATED)  # bot: accept silently, store nothing
        s.save()
        return Response({"received": True}, status=status.HTTP_201_CREATED)
