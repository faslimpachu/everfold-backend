from __future__ import annotations

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class TemplateCategory(TimeStampedModel):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    products = models.ManyToManyField("catalog.Product", related_name="template_categories", blank=True,
                                      help_text="Products the designs in this category can be printed as (a template's own list, when set, wins)")

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "template categories"

    def __str__(self) -> str:
        return self.name


class Template(TimeStampedModel):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120, unique=True)
    category = models.ForeignKey(TemplateCategory, on_delete=models.PROTECT, related_name="templates")
    description = models.TextField(blank=True)
    format_code = models.CharField(max_length=30, db_index=True)
    products = models.ManyToManyField("catalog.Product", related_name="templates", blank=True)
    preview_image = models.ImageField(upload_to="templates/", blank=True)
    tags = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True, help_text="Published (visible to customers)")
    is_featured = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    design_category = models.CharField(max_length=40, default="calendar")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    sort_order = models.PositiveIntegerField(default=0)
    current_version = models.ForeignKey("TemplateVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    # Template detail page
    STYLES = [("minimal", "Minimal and modern"), ("family", "Family-focused"), ("editorial", "Elegant editorial"),
              ("romantic", "Romantic and personal"), ("corporate", "Corporate and professional"), ("artistic", "Artistic and geometric"),
              ("botanical", "Botanical and natural"), ("photographic", "Photo-led")]
    design_style = models.CharField(max_length=20, choices=STYLES, blank=True)
    overview = models.TextField(blank=True, help_text="Design overview: the template's visual character (Markdown)")
    features = models.JSONField(default=list, blank=True, help_text='["Large photo on every month", ...]')
    related = models.ManyToManyField("self", symmetrical=False, blank=True, related_name="+", help_text="Curated related templates")
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=170, blank=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class TemplateVersion(models.Model):
    """Immutable snapshot of a template document. Designs reference the exact version."""

    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField()
    document = models.JSONField()
    allowed_fonts = models.JSONField(default=list, blank=True)
    palette = models.JSONField(default=list, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["template", "version"], name="unique_template_version")]

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError("Template versions are immutable; create a new version instead")
        super().save(*args, **kwargs)


class TemplateElement(models.Model):
    """Index of configurable placeholders in a template version (derived from the document)."""

    ROLES = [("photo", "Photo placeholder"), ("text", "Text placeholder"), ("calendar", "Calendar grid"), ("decoration", "Decoration")]
    template_version = models.ForeignKey(TemplateVersion, on_delete=models.CASCADE, related_name="elements")
    page_index = models.PositiveSmallIntegerField()
    element_id = models.CharField(max_length=64)
    element_type = models.CharField(max_length=20)
    role = models.CharField(max_length=20, choices=ROLES)
    label = models.CharField(max_length=80, blank=True)
    config = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["page_index", "id"]


class DesignResource(models.Model):
    """
    Admin-managed studio library item: graphic, font combination, text preset, palette,
    style collection, frame, grid, design category or mockup. `data` holds the same JSON
    shape as packages/design-core/src/studio/resources.json.
    """

    KINDS = [
        ("graphic", "Graphic"), ("font_combo", "Font combination"), ("text_preset", "Text preset"), ("palette", "Colour palette"),
        ("style", "Style collection"), ("frame", "Frame"), ("grid", "Grid"), ("category", "Design category"), ("mockup", "Mockup"),
        ("marker_style", "Special-date marker style"),
    ]
    kind = models.CharField(max_length=20, choices=KINDS, db_index=True)
    key = models.SlugField(max_length=80)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=60, blank=True, db_index=True)
    data = models.JSONField(default=dict)
    tags = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    is_builtin = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["kind", "sort_order", "name"]
        constraints = [models.UniqueConstraint(fields=["kind", "key"], name="unique_resource_key")]


class CreativeAsset(models.Model):
    """
    Creative Assets Library item (design studio → Assets). `data` holds EDITABLE document elements,
    never a flattened picture:  {"box": [w, h] mm, "placement": "center" | "background" | "page",
    "elements": [<design elements without ids>]}. Mockups hold {"scene": "<scene key>"} and are
    presentation-only (never inserted into artwork). Built-in assets are seeded from
    packages/design-core/src/studio/assets-library.json; admins add or edit more in the dashboard.
    """

    COLLECTIONS = [
        ("number-styles", "Year number styles"), ("text-combos", "Text combinations"), ("backgrounds", "Backgrounds"),
        ("effects", "Background styles & effects"), ("vectors", "Vector library"), ("brutalist", "Brutalist & geometric"),
        ("symbols", "Symbols & shapes"), ("patterns", "Pattern arts"), ("compositions", "Layout compositions"), ("mockups", "Mockups"),
    ]
    TYPES = [("elements", "Editable elements"), ("pattern", "Pattern"), ("background", "Background"), ("composition", "Composition"),
             ("mockup", "Mockup (preview only)"), ("raster", "Raster image")]
    STATUSES = [("draft", "Draft"), ("published", "Published"), ("archived", "Archived")]

    key = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=300, blank=True)
    collection = models.CharField(max_length=30, choices=COLLECTIONS, db_index=True)
    asset_type = models.CharField(max_length=20, choices=TYPES, default="elements")
    style = models.CharField(max_length=40, blank=True, db_index=True, help_text="e.g. luxury, minimal, brutalist, botanical")
    tags = models.JSONField(default=list, blank=True)
    colors = models.JSONField(default=list, blank=True, help_text="Main colours (for the colour filter)")
    compatibility = models.JSONField(default=list, blank=True, help_text="Design categories it suits; empty = all")
    data = models.JSONField(default=dict)
    preview_image = models.ImageField(upload_to="assets/", blank=True, help_text="Optional; otherwise the asset is previewed live")
    status = models.CharField(max_length=12, choices=STATUSES, default="published", db_index=True)
    is_featured = models.BooleanField(default=False)
    is_builtin = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1, editable=False)
    usage_count = models.PositiveIntegerField(default=0, editable=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["collection", "sort_order", "name"]
        indexes = [models.Index(fields=["collection", "status"])]

    def __str__(self) -> str:
        return f"{self.get_collection_display()}: {self.name}"

    def save(self, *args, **kwargs):
        # Version bumps whenever the editable content changes, so designs can tell which revision they used.
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).values_list("data", flat=True).first()
            if old is not None and old != self.data:
                self.version += 1
        super().save(*args, **kwargs)


class TemplateImage(models.Model):
    """Admin-uploaded artwork for a template page: mockups, month spreads, close-ups."""

    KINDS = [("mockup", "Desk mockup"), ("month", "Month preview"), ("detail", "Close-up / date grid"), ("typography", "Typography detail"),
             ("photo", "Photo placement example")]
    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="templates/gallery/")
    alt_text = models.CharField(max_length=160)
    kind = models.CharField(max_length=20, choices=KINDS, default="mockup")
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]
