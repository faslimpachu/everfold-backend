from __future__ import annotations

from rest_framework import serializers

from .models import Template, TemplateCategory, TemplateImage, TemplateVersion


class TemplateCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplateCategory
        fields = ["id", "name", "slug", "description"]


class TemplateListSerializer(serializers.ModelSerializer):
    category = TemplateCategorySerializer(read_only=True)
    preview_image_url = serializers.SerializerMethodField()
    current_version_id = serializers.IntegerField(read_only=True)
    palette = serializers.SerializerMethodField()
    fonts = serializers.SerializerMethodField()
    orientation = serializers.SerializerMethodField()

    class Meta:
        model = Template
        fields = ["id", "name", "slug", "description", "format_code", "category", "preview_image_url", "current_version_id", "is_featured", "tags",
                  "palette", "fonts", "design_style", "orientation", "updated_at"]

    def get_orientation(self, obj):
        page = obj.current_version.document.get("page", {}) if obj.current_version else {}
        return page.get("orientation") or ("landscape" if page.get("widthMm", 0) > page.get("heightMm", 0) else "portrait")

    def get_preview_image_url(self, obj):
        return obj.preview_image.url if obj.preview_image else None

    def get_palette(self, obj):
        return obj.current_version.palette if obj.current_version else []

    def get_fonts(self, obj):
        return obj.current_version.allowed_fonts if obj.current_version else []


class TemplateDetailSerializer(TemplateListSerializer):
    document = serializers.SerializerMethodField()
    version = serializers.SerializerMethodField()

    class Meta(TemplateListSerializer.Meta):
        fields = [*TemplateListSerializer.Meta.fields, "document", "version"]

    def get_document(self, obj):
        return obj.current_version.document if obj.current_version else None

    def get_version(self, obj):
        return obj.current_version.version if obj.current_version else None


class TemplateVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplateVersion
        fields = ["id", "version", "notes", "allowed_fonts", "palette", "created_at"]


class TemplateImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = TemplateImage
        fields = ["id", "url", "alt_text", "kind", "sort_order"]

    def get_url(self, obj):
        return obj.image.url if obj.image else None


class TemplatePageSerializer(TemplateDetailSerializer):
    design_style_label = serializers.CharField(source="get_design_style_display", read_only=True)
    images = TemplateImageSerializer(many=True, read_only=True)
    products = serializers.SerializerMethodField()
    related = serializers.SerializerMethodField()

    class Meta(TemplateDetailSerializer.Meta):
        fields = [*TemplateDetailSerializer.Meta.fields, "design_style_label", "overview", "features", "images", "seo_title", "seo_description",
                  "products", "related"]

    def get_products(self, obj):
        """Only the products this design can be printed as (see design_templates.compat), with print details."""
        from .compat import compatible_products

        out = []
        for p in compatible_products(obj).prefetch_related("variants").order_by("sort_order"):
            variants = [v for v in p.variants.all() if v.is_active and v.format_code == obj.format_code]
            v = min(variants, key=lambda v: v.price)
            out.append({"slug": p.slug, "name": p.name, "tagline": p.tagline, "variant_id": v.pk, "variant_name": v.name,
                        "price": str(v.price), "compare_at_price": str(v.compare_at_price) if v.compare_at_price else None,
                        "availability": p.availability, "width_mm": v.width_mm, "height_mm": v.height_mm,
                        "page_count": p.page_count, "paper_type": v.paper_type or p.paper_type, "binding_type": p.binding_type,
                        "production_days_min": p.production_days_min, "production_days_max": p.production_days_max})
        return out

    def get_related(self, obj):
        public = self.context["public"].exclude(pk=obj.pk)
        curated = list(public.filter(pk__in=obj.related.values_list("pk", flat=True)))
        if len(curated) < 4:
            # same direction first (category), then the same design style, always in the same format
            pool = public.filter(format_code=obj.format_code).exclude(pk__in=[t.pk for t in curated])
            same_cat = list(pool.filter(category=obj.category).order_by("-is_featured", "sort_order")[: 8 - len(curated)])
            curated += same_cat
            if len(curated) < 4 and obj.design_style:
                curated += list(pool.filter(design_style=obj.design_style).exclude(pk__in=[t.pk for t in curated])[: 8 - len(curated)])
        return TemplateListSerializer(curated[:8], many=True).data
