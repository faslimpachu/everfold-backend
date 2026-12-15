from __future__ import annotations

from django.db.models import Avg, Count
from rest_framework import serializers

from .models import Product, ProductAddOn, ProductCategory, ProductFormat, ProductImage, ProductVariant, Review


def media_url(field) -> str | None:
    return field.url if field else None


class CategorySerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = ProductCategory
        fields = ["id", "name", "slug", "tagline", "description", "image_url", "is_featured", "sort_order", "seo_title", "seo_description", "updated_at"]

    def get_image_url(self, obj):
        return media_url(obj.image)


class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "alt_text", "kind", "sort_order"]

    def get_url(self, obj):
        return media_url(obj.image)


class ProductFormatSerializer(serializers.ModelSerializer):
    """Public view of a format. Production specs are only exposed once the printer has confirmed them."""

    page = serializers.SerializerMethodField()
    pixels = serializers.SerializerMethodField()
    preview_image_url = serializers.SerializerMethodField()
    production_specs = serializers.SerializerMethodField()

    class Meta:
        model = ProductFormat
        fields = ["id", "code", "name", "slug", "orientation", "width_mm", "height_mm", "dpi", "bleed_mm", "safe_margin_mm",
                  "binding_clearance_mm", "binding_position", "default_page_count", "supported_years", "description",
                  "preview_image_url", "mockup_config", "page", "pixels", "production_specs", "sort_order"]

    def get_page(self, obj):
        return obj.page_spec()

    def get_pixels(self, obj):
        from .formats import geometry

        g = geometry(obj.page_spec())
        return {"trim": g["trimPx"], "bleed": g["bleedPx"]}

    def get_preview_image_url(self, obj):
        return obj.preview_image.url if obj.preview_image else None

    def get_production_specs(self, obj):
        specs = obj.production_specs or {}
        return specs if specs.get("confirmed") else None


class VariantSerializer(serializers.ModelSerializer):
    page = serializers.SerializerMethodField()
    orientation = serializers.CharField(read_only=True)
    format = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = ["id", "name", "sku", "format_code", "price", "compare_at_price", "paper_type", "is_default", "page", "stock_quantity",
                  "orientation", "format"]

    def get_format(self, obj):
        f = obj.format
        if not f:
            return None
        return {"code": f.code, "name": f.name, "orientation": f.orientation, "description": f.description,
                "width_mm": str(f.width_mm.normalize()), "height_mm": str(f.height_mm.normalize()),
                "preview_image_url": f.preview_image.url if f.preview_image else None}

    def get_page(self, obj):
        return obj.page_spec()


class AddOnSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductAddOn
        fields = ["id", "code", "name", "description", "price"]


class ProductListSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    image = serializers.SerializerMethodField()
    price_from = serializers.SerializerMethodField()
    compare_at_price = serializers.SerializerMethodField()
    preview_template = serializers.SerializerMethodField()
    collections = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "name", "slug", "tagline", "product_type", "category", "category_name", "image", "price_from", "compare_at_price",
                  "availability", "is_featured", "is_bestseller", "is_gift_pick", "production_days_min", "production_days_max",
                  "preview_template", "collections", "updated_at"]

    def get_preview_template(self, obj):
        t = obj.preview_template
        if not t or not t.is_active or t.is_archived:
            return None
        orientation = self.context.get("orientation")
        if orientation in ("portrait", "landscape"):
            t = self._in_orientation(t, orientation) or t
        return {"slug": t.slug, "name": t.name, "format_code": t.format_code, "preview_image_url": t.preview_image.url if t.preview_image else None}

    def _in_orientation(self, t, orientation):
        """The same design drawn for the other orientation (a separate layout, never a rotated copy)."""
        from apps.design_templates.views import format_codes_for

        cache = self.context.setdefault("_orientation_codes", {})
        codes = cache.get(orientation)
        if codes is None:
            codes = cache[orientation] = format_codes_for(orientation)
        if t.format_code in codes:
            return t
        from apps.design_templates.models import Template

        same = Template.objects.filter(name=t.name, is_active=True, is_archived=False, current_version__isnull=False)
        managed = ProductFormat.objects.filter(orientation=orientation, is_archived=False).values_list("code", flat=True)
        # Prefer the managed launch format (A5) over a legacy size of the same orientation.
        return same.filter(format_code__in=list(managed)).order_by("id").first() or same.filter(format_code__in=codes).order_by("id").first()

    def get_collections(self, obj):
        return [{"slug": c.slug, "name": c.name} for c in [obj.category, *obj.collections.all()] if c.is_active and not c.is_archived]

    def _active_variants(self, obj):
        return [v for v in obj.variants.all() if v.is_active]

    def get_image(self, obj):
        img = next(iter(obj.images.all()), None)
        return {"url": media_url(img.image), "alt": img.alt_text} if img else None

    def get_price_from(self, obj):
        prices = [v.price for v in self._active_variants(obj)]
        return str(min(prices)) if prices else None

    def get_compare_at_price(self, obj):
        variants = sorted(self._active_variants(obj), key=lambda v: v.price)
        return str(variants[0].compare_at_price) if variants and variants[0].compare_at_price else None


class ProductDetailSerializer(ProductListSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    variants = serializers.SerializerMethodField()
    addons = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = [*ProductListSerializer.Meta.fields, "description", "highlights", "paper_type", "binding_type", "page_count", "print_spec",
                  "images", "variants", "addons", "rating", "seo_title", "seo_description", "overview", "features", "customization_options",
                  "specifications", "size_material", "delivery_info", "faqs"]

    def get_variants(self, obj):
        return VariantSerializer(self._active_variants(obj), many=True).data

    def get_addons(self, obj):
        return AddOnSerializer([a for a in obj.addons.all() if a.is_active], many=True).data

    def get_rating(self, obj):
        agg = Review.objects.filter(product=obj, is_approved=True).aggregate(avg=Avg("rating"), count=Count("id"))
        return {"average": round(agg["avg"], 1) if agg["avg"] else None, "count": agg["count"]}


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "display_name", "rating", "title", "body", "created_at"]
