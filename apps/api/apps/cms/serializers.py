from __future__ import annotations

from rest_framework import serializers

from .models import FAQ, Banner, CMSPage, ContactMessage, HomepageSection, NewsletterSubscriber, SiteSettings, Testimonial


def _url(field):
    return field.url if field else None


def optional_indian_mobile(value: str) -> str:
    """Blank stays blank; otherwise a 10-digit Indian mobile (with or without +91), stored as +91XXXXXXXXXX."""
    from apps.accounts.services import normalize_phone
    from common.exceptions import DomainError

    if not (value or "").strip():
        return ""
    try:
        return normalize_phone(value)
    except DomainError as exc:
        raise serializers.ValidationError(str(exc)) from exc


class SiteSettingsSerializer(serializers.ModelSerializer):
    logo_url = serializers.SerializerMethodField()
    favicon_url = serializers.SerializerMethodField()
    og_image_url = serializers.SerializerMethodField()
    calendar_year = serializers.SerializerMethodField()

    class Meta:
        model = SiteSettings
        exclude = ["id", "created_at", "logo", "favicon", "og_image"]

    def get_logo_url(self, obj):
        return _url(obj.logo)

    def get_og_image_url(self, obj):
        return _url(obj.og_image)

    def get_calendar_year(self, obj):
        from django.conf import settings

        return settings.CALENDAR_YEAR

    def get_favicon_url(self, obj):
        return _url(obj.favicon)


class HomepageSectionSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    mobile_image_url = serializers.SerializerMethodField()

    class Meta:
        model = HomepageSection
        fields = ["key", "section_type", "eyebrow", "title", "subtitle", "image_url", "mobile_image_url", "image_alt", "cta_label", "cta_href",
                  "secondary_cta_label", "secondary_cta_href", "data", "sort_order"]

    def get_image_url(self, obj):
        return _url(obj.image)

    def get_mobile_image_url(self, obj):
        return _url(obj.mobile_image)


class BannerSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = ["id", "title", "subtitle", "image_url", "href", "placement"]

    def get_image_url(self, obj):
        return _url(obj.image)


class CMSPageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CMSPage
        fields = ["slug", "title", "body", "seo_title", "seo_description", "updated_at", "is_policy", "version", "effective_date"]

    def to_representation(self, instance):
        from .policy_text import render_policy

        data = super().to_representation(instance)
        data["body"] = render_policy(data["body"])  # seller and contact details from Site settings
        return data


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = ["id", "question", "answer", "category"]


class TestimonialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = ["id", "name", "location", "quote", "rating"]


class NewsletterSerializer(serializers.ModelSerializer):
    consent = serializers.BooleanField(write_only=True)

    class Meta:
        model = NewsletterSubscriber
        fields = ["email", "consent"]

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("Please agree to receive emails.")
        return value

    def create(self, validated_data):
        validated_data.pop("consent")
        obj, _ = NewsletterSubscriber.objects.get_or_create(email=validated_data["email"].lower(),
                                                            defaults={"consent_text": "Agreed to receive offers by email"})
        return obj


class ContactSerializer(serializers.ModelSerializer):
    # spam trap: a field people never see; bots fill it in
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = ContactMessage
        fields = ["topic", "name", "email", "phone", "order_number", "message", "website"]

    def validate_phone(self, value):
        return optional_indian_mobile(value)
