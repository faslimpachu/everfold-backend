from __future__ import annotations

from django.core.validators import RegexValidator
from django.db import models

from common.models import TimeStampedModel

hex_color = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Use #RRGGBB")


class SiteSettings(TimeStampedModel):
    """Singleton brand/identity configuration. Nothing brand-specific is hard-coded."""

    brand_name = models.CharField(max_length=80, default="Your Brand")
    tagline = models.CharField(max_length=160, blank=True, default="Personalised calendars, made with love")
    logo = models.ImageField(upload_to="brand/", blank=True)
    favicon = models.ImageField(upload_to="brand/", blank=True)
    primary_color = models.CharField(max_length=7, default="#0C0C0C", validators=[hex_color])
    accent_color = models.CharField(max_length=7, default="#FC3B00", validators=[hex_color])
    background_color = models.CharField(max_length=7, default="#FFFFFF", validators=[hex_color])
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=20, blank=True)
    whatsapp_number = models.CharField(max_length=20, blank=True)
    business_address = models.TextField(blank=True)
    gstin = models.CharField(max_length=20, blank=True)
    # Seller and grievance details shown on the policy pages (Consumer Protection (E-Commerce) Rules, 2020)
    legal_name = models.CharField(max_length=160, blank=True, help_text="Registered business name, e.g. the proprietorship, LLP or company that sells")
    grievance_officer_name = models.CharField(max_length=120, blank=True)
    grievance_officer_email = models.EmailField(blank=True, help_text="Leave blank to use the support email")
    social_links = models.JSONField(default=dict, blank=True, help_text='{"instagram": "https://…"}')
    announcement = models.CharField(max_length=200, blank=True)
    footer_text = models.TextField(blank=True)
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=170, blank=True)
    og_image = models.ImageField(upload_to="brand/", blank=True, help_text="Default social sharing image (1200×630)")
    navigation = models.JSONField(default=list, blank=True, help_text='Header menu: [{"label": "Collections", "href": "/products", "enabled": true}]')
    header_cta_label = models.CharField(max_length=40, blank=True, default="Create Your Calendar")
    header_cta_href = models.CharField(max_length=200, blank=True, default="/create")
    footer_columns = models.JSONField(default=list, blank=True, help_text='[{"title": "Shop", "links": [{"label": "Templates", "href": "/templates"}]}]')
    city = models.CharField(max_length=80, blank=True, help_text="Business city, e.g. Kannur (used in structured data)")
    region = models.CharField(max_length=80, blank=True, help_text="State, e.g. Kerala")
    postal_code = models.CharField(max_length=12, blank=True)
    service_area = models.CharField(max_length=160, blank=True, help_text="e.g. Delivering across India")
    google_business_url = models.URLField(blank=True, help_text="Google Business Profile link, if the business has one")
    google_site_verification = models.CharField(max_length=100, blank=True, help_text="Search Console HTML-tag verification token")
    price_note = models.CharField(max_length=120, blank=True, default="", help_text="Shown in the footer and on invoices. Mention GST only when the business is registered")
    rights_declaration = models.TextField(
        default="I confirm that I own or have permission to use and print every photo and artwork I upload, "
        "and that they do not infringe anyone's rights."
    )
    photo_retention_note = models.TextField(
        default="Your photos are private. Photos in unsaved guest designs are deleted after 30 days; photos used in "
        "orders are kept for 180 days after delivery for reprints, then deleted. You can delete your photos at any time."
    )

    def clean(self):
        from .links import validate_footer_columns, validate_link, validate_navigation

        validate_navigation(self.navigation)
        validate_footer_columns(self.footer_columns)
        if self.header_cta_href:
            validate_link(self.header_cta_href, "Header button")

    class Meta:
        verbose_name_plural = "site settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "SiteSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class HomepageSection(TimeStampedModel):
    TYPES = [
        ("hero", "Hero"),
        ("final_cta", "Final call to action"),
        ("featured_products", "Featured collections"),
        ("collections", "Popular templates"),
        ("how_it_works", "How it works"),
        ("showcase", "Personalisation showcase"),
        ("creations", "Customer creations"),
        ("bestsellers", "Best sellers"),
        ("gifting", "Gifting"),
        ("corporate", "Corporate gifting"),
        ("testimonials", "Testimonials"),
        ("faqs", "FAQs"),
        ("newsletter", "Newsletter"),
    ]
    key = models.SlugField(max_length=60, unique=True)
    section_type = models.CharField(max_length=32, choices=TYPES)
    eyebrow = models.CharField(max_length=80, blank=True)
    title = models.CharField(max_length=160)
    subtitle = models.TextField(blank=True)
    image = models.ImageField(upload_to="cms/", blank=True)
    image_alt = models.CharField(max_length=160, blank=True)
    mobile_image = models.ImageField(upload_to="cms/", blank=True, help_text="Optional portrait image for phones")
    cta_label = models.CharField(max_length=40, blank=True)
    cta_href = models.CharField(max_length=200, blank=True)
    secondary_cta_label = models.CharField(max_length=40, blank=True)
    secondary_cta_href = models.CharField(max_length=200, blank=True)
    data = models.JSONField(default=dict, blank=True, help_text="Section-specific items, e.g. steps")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]


class Banner(TimeStampedModel):
    PLACEMENTS = [("announcement", "Announcement bar"), ("home", "Homepage"), ("listing", "Product listing")]
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to="banners/", blank=True)
    href = models.CharField(max_length=200, blank=True)
    placement = models.CharField(max_length=20, choices=PLACEMENTS, default="home")
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]


class CMSPage(TimeStampedModel):
    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=160)
    body = models.TextField(help_text="Markdown")
    seo_title = models.CharField(max_length=70, blank=True)
    seo_description = models.CharField(max_length=170, blank=True)
    is_published = models.BooleanField(default=True)
    # Policies: the live text above is what customers see and accept; the draft is prepared, previewed
    # and only replaces it when staff publish it (which bumps the version and sets the effective date).
    is_policy = models.BooleanField(default=False, db_default=False, help_text="Legal / policy page (versioned; checkout records the version accepted)")
    version = models.PositiveIntegerField(default=1, db_default=1)
    effective_date = models.DateField(null=True, blank=True)
    draft_body = models.TextField(blank=True, default="", db_default="", help_text="Unpublished replacement text (Markdown). Preview, then publish.")
    review_notes = models.TextField(blank=True, default="", db_default="", help_text="Internal: what still needs owner / legal confirmation")

    class Meta:
        ordering = ["slug"]

    def publish_draft(self, *, effective_date=None) -> None:
        from django.utils import timezone

        if not self.draft_body.strip():
            raise ValueError("There is no draft to publish.")
        self.body = self.draft_body
        self.draft_body = ""
        self.version += 1
        self.effective_date = effective_date or timezone.localdate()
        self.is_published = True
        self.save()


class FAQ(TimeStampedModel):
    question = models.CharField(max_length=200)
    answer = models.TextField()
    category = models.CharField(max_length=60, default="General")
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    show_on_home = models.BooleanField(default=False)

    class Meta:
        ordering = ["category", "sort_order", "id"]


class Testimonial(TimeStampedModel):
    name = models.CharField(max_length=80)
    location = models.CharField(max_length=80, blank=True)
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(default=5)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    consent_text = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)


class ContactMessage(models.Model):
    TOPICS = [
        ("order", "An existing order"),
        ("design", "Help with a design"),
        ("bulk", "Corporate or bulk orders"),
        ("partnership", "Partnerships and press"),
        ("other", "Something else"),
    ]
    topic = models.CharField(max_length=20, choices=TOPICS, default="other", db_default="other")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    order_number = models.CharField(max_length=32, blank=True)
    message = models.TextField(max_length=3000)
    handled = models.BooleanField(default=False)
    staff_note = models.TextField(blank=True, default="", db_default="", help_text="Internal note, never shown to the customer")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
