from __future__ import annotations

from rest_framework import serializers

from common.storage import private_storage

from .assets import asset_payload
from .models import Design, DesignAsset, DesignVersion
from .validation import referenced_asset_ids


class DesignCreateSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    template_version_id = serializers.IntegerField(required=False, allow_null=True)
    template_slug = serializers.SlugField(required=False, allow_blank=True)
    document = serializers.JSONField(required=False)
    title = serializers.CharField(required=False, max_length=120, allow_blank=True)


class DesignSaveSerializer(serializers.Serializer):
    document = serializers.JSONField()
    base_revision = serializers.IntegerField(min_value=1)
    title = serializers.CharField(required=False, max_length=120, allow_blank=True)


class DesignListSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id")
    product_name = serializers.CharField(source="product.name", default="")
    product_slug = serializers.CharField(source="product.slug", default="")
    variant_name = serializers.CharField(source="variant.name", default="")
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = Design
        fields = ["id", "title", "status", "revision", "kind", "category", "product_name", "product_slug", "variant_name", "thumbnail_url", "created_at", "updated_at"]

    def get_thumbnail_url(self, obj) -> str | None:
        return private_storage().signed_url(obj.thumbnail_key) if obj.thumbnail_key else None


class DesignDetailSerializer(DesignListSerializer):
    document = serializers.JSONField()
    product = serializers.SerializerMethodField()
    variant = serializers.SerializerMethodField()
    assets = serializers.SerializerMethodField()

    class Meta(DesignListSerializer.Meta):
        fields = [*DesignListSerializer.Meta.fields, "document", "product", "variant", "assets", "is_template_draft"]

    def get_product(self, obj) -> dict | None:
        if not obj.product_id:
            return None
        return {"id": obj.product_id, "slug": obj.product.slug, "name": obj.product.name, "type": obj.product.product_type}

    def get_variant(self, obj) -> dict | None:
        v = obj.variant
        if v is None:
            return None
        return {"id": v.pk, "name": v.name, "formatCode": v.format_code, "price": str(v.price), "page": v.page_spec()}

    def get_assets(self, obj) -> dict:
        ids = referenced_asset_ids(obj.document)
        assets = DesignAsset.objects.filter(public_id__in=ids, deleted_at__isnull=True)
        return {str(a.public_id): asset_payload(a) for a in assets}


class DesignVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DesignVersion
        fields = ["version", "revision", "reason", "label", "created_at"]


class AssetUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    rights_confirmed = serializers.BooleanField()
