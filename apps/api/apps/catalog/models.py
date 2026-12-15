from __future__ import annotations

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from common.models import SoftDeleteModel, TimeStampedModel

MONEY = {"max_digits": 10, "decimal_places": 2}


class ProductCategory(TimeStampedModel):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False, help_text="Show as a featured collection on the homepage")
    is_archived = models.BooleanField(default=False, help_text="Archived collections are hidden everywhere but keep their data")
    tagline = models.CharField(max_length=160, blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=170, blank=True)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "product categories"

    def __str__(self) -> str:
        return self.name


class Product(TimeStampedModel, SoftDeleteModel):
    """A sellable personalised product. Designed to extend beyond calendars (kind)."""

    KINDS = [("calendar", "Calendar")]  # future: photobook, planner, poster, card …
    TYPES = [
        ("classic_wall", "Classic Wall Calendar"),
        ("premium_wall", "Premium Wall Calendar"),
        ("desk", "Desk Calendar"),
        ("premium_desk", "Premium Desk Calendar"),
        ("family_photo", "Family Photo Calendar"),
        ("corporate", "Corporate Calendar"),
        ("family_desk", "Family Desk Calendar"),
        ("couple_desk", "Couple Desk Calendar"),
        ("personal_desk", "Personal Desk Calendar"),
        ("corporate_desk", "Corporate Desk Calendar"),
        ("gift_desk", "Premium Gift Desk Calendar"),
    ]
    AVAILABILITY = [("in_stock", "Available"), ("made_to_order", "Made to order"), ("preorder", "Pre-order"), ("out_of_stock", "Out of stock")]

    category = models.ForeignKey(ProductCategory, on_delete=models.PROTECT, related_name="products", help_text="Primary collection")
    collections = models.ManyToManyField(ProductCategory, related_name="collection_products", blank=True,
                                         help_text="Other collections this product also appears in")
    kind = models.CharField(max_length=20, choices=KINDS, default="calendar")
    product_type = models.CharField(max_length=32, choices=TYPES)
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=120, unique=True)
    tagline = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True, help_text="Markdown")
    highlights = models.JSONField(default=list, blank=True)
    paper_type = models.CharField(max_length=120, blank=True)
    binding_type = models.CharField(max_length=120, blank=True)
    page_count = models.PositiveSmallIntegerField(default=13)
    production_days_min = models.PositiveSmallIntegerField(default=3)
    production_days_max = models.PositiveSmallIntegerField(default=5)
    print_spec = models.JSONField(default=dict, blank=True, help_text="Extra print specifications for the printer")
    availability = models.CharField(max_length=20, choices=AVAILABILITY, default="made_to_order")
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_bestseller = models.BooleanField(default=False)
    is_gift_pick = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=170, blank=True)
    # Product page content. Every section only renders when it has been filled in
    overview = models.TextField(blank=True, help_text="Product overview (Markdown)")
    features = models.JSONField(default=list, blank=True, help_text='[{"title": "...", "body": "..."}]')
    customization_options = models.JSONField(default=list, blank=True, help_text='["Your photographs", "Special dates", ...]')
    specifications = models.JSONField(default=list, blank=True, help_text='[{"label": "Binding", "value": "..."}]')
    size_material = models.TextField(blank=True, help_text="Size and material information")
    delivery_info = models.TextField(blank=True, help_text="Production and delivery notes")
    faqs = models.JSONField(default=list, blank=True, help_text='[{"question": "...", "answer": "..."}]')
    preview_template = models.ForeignKey("design_templates.Template", on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                         help_text="Template shown as the live design preview")

    class Meta:
        ordering = ["sort_order", "name"]
        indexes = [models.Index(fields=["is_active", "product_type"])]

    def __str__(self) -> str:
        return self.name

    @property
    def is_purchasable(self) -> bool:
        return self.is_active and self.deleted_at is None and self.availability != "out_of_stock"


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    KINDS = [("product", "Product"), ("mockup", "Desk mockup"), ("detail", "Close-up detail"), ("design", "Design preview"),
             ("lifestyle", "Lifestyle"), ("packaging", "Packaging")]
    image = models.ImageField(upload_to="products/")
    alt_text = models.CharField(max_length=160)
    kind = models.CharField(max_length=20, choices=KINDS, default="product")
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]


class ProductFormat(TimeStampedModel):
    """
    A printable product format (paper size + orientation), the single source of truth for page geometry.
    Variants, templates and designs reference it by `code`. Physical millimetres are authoritative; pixel sizes
    are derived (see apps.catalog.formats).
    """

    ORIENTATIONS = [("portrait", "Portrait"), ("landscape", "Landscape")]
    BINDING_POSITIONS = [("top", "Top"), ("left", "Left"), ("none", "None")]

    code = models.CharField(max_length=30, unique=True, help_text="Compatibility key used by variants and templates, e.g. A5_PORTRAIT")
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    product_category = models.CharField(max_length=40, default="desk_calendar", help_text="Kind of product this format is for")
    orientation = models.CharField(max_length=10, choices=ORIENTATIONS)
    width_mm = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(Decimal("20"))])
    height_mm = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(Decimal("20"))])
    dpi = models.PositiveIntegerField(default=300, validators=[MinValueValidator(72)])
    bleed_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("3"))
    safe_margin_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5"))
    binding_clearance_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("15"),
                                               help_text="Keep text and calendar grids clear of the binding edge")
    binding_position = models.CharField(max_length=10, choices=BINDING_POSITIONS, default="top")
    default_page_count = models.PositiveIntegerField(default=13)
    supported_years = models.JSONField(default=list, blank=True, help_text="Calendar years this format is sold for, e.g. [2027]")
    preview_image = models.ImageField(upload_to="formats/", blank=True)
    mockup_config = models.JSONField(default=dict, blank=True, help_text="Mockup assets/scenes for this orientation")
    production_specs = models.JSONField(default=dict, blank=True,
                                        help_text="Paper, finish, binding, stand … Shown to customers only when 'confirmed' is true")
    description = models.CharField(max_length=240, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_published = models.BooleanField(default=False, help_text="Offered on the storefront")
    is_archived = models.BooleanField(default=False, help_text="Archived formats keep their data for past orders but can't be used")

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.width_mm.normalize():f} × {self.height_mm.normalize():f} mm)"

    def clean(self) -> None:
        from django.core.exceptions import ValidationError

        if self.width_mm and self.height_mm:
            if self.orientation == "portrait" and self.width_mm > self.height_mm:
                raise ValidationError({"orientation": "A portrait format must be taller than it is wide."})
            if self.orientation == "landscape" and self.width_mm < self.height_mm:
                raise ValidationError({"orientation": "A landscape format must be wider than it is tall."})

    def page_spec(self) -> dict:
        return {
            "widthMm": float(self.width_mm), "heightMm": float(self.height_mm), "bleedMm": float(self.bleed_mm),
            "safeMm": float(self.safe_margin_mm), "dpi": self.dpi, "orientation": self.orientation,
            "bindingMm": float(self.binding_clearance_mm) if self.binding_position != "none" else 0,
            "bindingPosition": self.binding_position,
        }


class ProductVariant(TimeStampedModel):
    """Size/paper option with its own print geometry and price."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(max_length=120)
    sku = models.CharField(max_length=60, unique=True)
    format = models.ForeignKey(ProductFormat, on_delete=models.PROTECT, null=True, blank=True, related_name="variants",
                               help_text="When set, size, bleed, safe margin and DPI come from the format")
    format_code = models.CharField(max_length=30, help_text="Template compatibility key, e.g. A5_PORTRAIT")
    width_mm = models.DecimalField(max_digits=7, decimal_places=2)
    height_mm = models.DecimalField(max_digits=7, decimal_places=2)
    bleed_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("3"))
    safe_margin_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("6"))
    dpi = models.PositiveIntegerField(default=300)
    paper_type = models.CharField(max_length=120, blank=True)
    price = models.DecimalField(**MONEY, validators=[MinValueValidator(Decimal("0"))])
    compare_at_price = models.DecimalField(**MONEY, null=True, blank=True)
    cost_price = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Production cost (reports only)")
    weight_grams = models.PositiveIntegerField(default=400)
    stock_quantity = models.PositiveIntegerField(null=True, blank=True, help_text="Blank = made to order")
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "price"]
        constraints = [
            models.UniqueConstraint(fields=["product"], condition=Q(is_default=True), name="one_default_variant_per_product"),
        ]

    def __str__(self) -> str:
        return f"{self.product.name}: {self.name}"

    def save(self, *args, **kwargs):
        if self.format_id:  # the format is the single source of truth for geometry
            f = self.format
            self.format_code = f.code
            self.width_mm, self.height_mm, self.bleed_mm, self.safe_margin_mm, self.dpi = f.width_mm, f.height_mm, f.bleed_mm, f.safe_margin_mm, f.dpi
            if kwargs.get("update_fields"):
                kwargs["update_fields"] = list({*kwargs["update_fields"], "format_code", "width_mm", "height_mm", "bleed_mm", "safe_margin_mm", "dpi"})
        super().save(*args, **kwargs)

    @property
    def orientation(self) -> str:
        return "landscape" if self.width_mm > self.height_mm else "portrait"

    def page_spec(self) -> dict:
        return {
            "widthMm": float(self.width_mm),
            "heightMm": float(self.height_mm),
            "bleedMm": float(self.bleed_mm),
            "safeMm": float(self.safe_margin_mm),
            "dpi": self.dpi,
            "orientation": self.orientation,
            **({"bindingMm": float(self.format.binding_clearance_mm) if self.format.binding_position != "none" else 0,
                "bindingPosition": self.format.binding_position} if self.format_id else {}),
        }


class ProductAddOn(TimeStampedModel):
    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    price = models.DecimalField(**MONEY, validators=[MinValueValidator(Decimal("0"))])
    cost_price = models.DecimalField(**MONEY, default=Decimal("0"))
    products = models.ManyToManyField(Product, related_name="addons", blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self) -> str:
        return self.name


class Review(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    order_number = models.CharField(max_length=32, blank=True)
    display_name = models.CharField(max_length=80)
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=120, blank=True)
    body = models.TextField(blank=True)
    is_approved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name="review_rating_range")]
