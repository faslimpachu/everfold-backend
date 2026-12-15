"""
Development / demo seed data. NEVER run against production: refuses unless ENVIRONMENT is
development or test (or --force-staging). Idempotent: re-running updates in place.
"""
from __future__ import annotations

import io
import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from apps.accounts.models import User
from apps.calendars.engine import month_grid, weekday_labels
from apps.calendars.models import Holiday, HolidaySet
from apps.cart.models import Coupon, Discount
from apps.catalog.models import Product, ProductAddOn, ProductCategory, ProductImage, ProductVariant
from apps.cms.content_defaults import DEFAULT_FOOTER_COLUMNS, DEFAULT_NAVIGATION, FINAL_CTA, SECTION_COPY
from apps.cms.models import FAQ, CMSPage, HomepageSection, SiteSettings, Testimonial
from apps.design_templates.models import Template, TemplateCategory
from apps.design_templates.services import publish_version
from apps.fulfillment.models import FulfillmentPartner
from apps.notifications.models import NotificationTemplate
from apps.shipping.models import ShippingRate
from common.fonts import font_file
from common.sample_images import landscape

SEED_DIR = Path(__file__).resolve().parents[3] / "design_templates" / "seed"

CATEGORIES = [
    ("wall-calendars", "Wall Calendars", "Your favourite moments, beautifully displayed."),
    ("desk-calendars", "Desk Calendars", "A little inspiration for every day."),
    ("family-calendars", "Family Calendars", "Keep everyone's special moments together."),
    ("corporate-calendars", "Corporate Calendars", "Branded calendars for clients, partners and teams."),
]

PRODUCTS = [
    {
        "slug": "classic-wall-calendar", "name": "Classic Wall Calendar", "type": "classic_wall", "category": "wall-calendars", "seed": 1,
        "tagline": "Thirteen pages of your favourite photos on A4", "paper": "170 gsm matte art paper", "binding": "Wire-O with hanging hook",
        "featured": True, "bestseller": True, "gift": True,
        "variants": [("A4 Portrait", "CAL-WALL-A4", "A4P", 210, 297, 6, "799", "999", "260", True)],
        "highlights": ["12 months + cover", "Your photos on every page", "Add birthdays & anniversaries", "Printed in India on 170 gsm matte paper"],
    },
    {
        "slug": "premium-wall-calendar", "name": "Premium Wall Calendar", "type": "premium_wall", "category": "wall-calendars", "seed": 2,
        "tagline": "Gallery-size A3 pages on heavyweight paper", "paper": "250 gsm silk art paper", "binding": "Premium Wire-O, metal hanger",
        "featured": True, "bestseller": False, "gift": True,
        "variants": [("A3 Portrait", "CAL-WALL-A3", "A3P", 297, 420, 8, "1499", "1799", "520", True)],
        "highlights": ["Large A3 format", "Heavyweight 250 gsm silk paper", "Vivid, fade-resistant inks", "Gift-ready rigid envelope"],
    },
    {
        "slug": "desk-calendar", "name": "Desk Calendar", "type": "desk", "category": "desk-calendars", "seed": 3,
        "tagline": "A5 easel calendar for your desk", "paper": "200 gsm matte card", "binding": "Wire-O on kraft easel stand",
        "featured": True, "bestseller": True, "gift": True,
        "variants": [("A5 Landscape", "CAL-DESK-A5", "DESK", 210, 148, 5, "599", "749", "190", True)],
        "highlights": ["Stands on its own", "Fits any desk", "Photo + dates on every month", "Kraft board easel"],
    },
    {
        "slug": "premium-desk-calendar", "name": "Premium Desk Calendar", "type": "premium_desk", "category": "desk-calendars", "seed": 4,
        "tagline": "Larger 10 × 8 in desk calendar with a wooden stand", "paper": "300 gsm silk card", "binding": "Wire-O on wooden stand",
        "featured": False, "bestseller": False, "gift": True,
        "variants": [("10 × 8 in Landscape", "CAL-DESK-L", "DESK_L", 254, 203, 6, "999", "1199", "360", True)],
        "highlights": ["Bigger photos", "Solid wood stand", "300 gsm silk card", "Premium gift box"],
    },
    {
        "slug": "family-photo-calendar", "name": "Family Photo Calendar", "type": "family_photo", "category": "family-calendars", "seed": 5,
        "tagline": "Planner grid with space for every family date", "paper": "200 gsm matte art paper", "binding": "Wire-O with hanging hook",
        "featured": True, "bestseller": True, "gift": False,
        "variants": [("A3 Portrait", "CAL-FAM-A3", "A3P", 297, 420, 8, "1299", None, "480", True),
                     ("A4 Portrait", "CAL-FAM-A4", "A4P", 210, 297, 6, "899", None, "280", False)],
        "highlights": ["Writable date boxes", "Birthdays printed on the right day", "Up to 3 photos a month", "Choose Monday or Sunday start"],
    },
    {
        "slug": "corporate-calendar", "name": "Corporate Calendar", "type": "corporate", "category": "corporate-calendars", "seed": 0,
        "tagline": "Branded calendars for clients and teams", "paper": "200 gsm matte art paper", "binding": "Wire-O",
        "featured": False, "bestseller": False, "gift": False,
        "variants": [("A4 Wall", "CAL-CORP-A4", "A4P", 210, 297, 6, "699", None, "240", True),
                     ("A5 Desk", "CAL-CORP-DESK", "DESK", 210, 148, 5, "549", None, "180", False)],
        "highlights": ["Your logo and brand colours", "Company milestones on the dates", "Volume pricing available", "GST invoice"],
    },
]

ADDONS = [
    ("gift-wrap", "Gift wrapping", "Kraft wrap with ribbon and a handwritten note", "149", "40", None),
    ("rigid-envelope", "Rigid protective envelope", "Extra protection in transit", "79", "25", None),
    ("wooden-stand-upgrade", "Wooden stand upgrade", "Swap the kraft easel for solid wood", "249", "120", ["desk-calendar"]),
]

PAGES = {
    "about": ("About us", "We make personalised calendars that turn a year of photos into something you'll look at every day.\n\nEvery calendar is designed by you on your phone and printed to order in India."),
    "how-it-works": ("How it works", (
        "Twelve months. Countless memories. Create something personal that makes every day a little more special.\n\n"
        "## 01. Choose Your Style\n\nDiscover a design that feels like you.\n\n"
        "## 02. Add Your Memories\n\nUpload your favourite photographs and personalize every detail.\n\n"
        "## 03. Preview Every Page\n\nSee your creation before placing your order.\n\n"
        "## 04. Made Just for You\n\nWe print and deliver your personalized creation to your doorstep."
    )),
    "contact": ("Contact us", "Questions about an order or a design? Write to us using the form or the contact details below. We reply within one working day."),
    "privacy-policy": ("Privacy policy", "**Draft. Review with your legal adviser before launch.**\n\nWe collect your mobile number, name, email and delivery address to process orders. Photos you upload are private: they are stored in a private bucket, shown only to you and to our production team for printing, and never used for marketing without your explicit permission.\n\nGuest designs and photos that are not ordered are deleted after 30 days. Photos used in orders are kept for 180 days after delivery so we can reprint if anything goes wrong, then deleted. You can delete your photos at any time from your account.\n\nPayments are processed by our payment partner; we never see or store your card details."),
    "terms": ("Terms and conditions", "**Draft. Review with your legal adviser before launch.**\n\nBy uploading photos you confirm you own them or have permission to print them. We may refuse to print content that is unlawful or infringes others' rights. Colours may vary slightly between screens and print."),
    "shipping-policy": ("Shipping policy", "**Draft: confirm with your courier partners.**\n\nCalendars are printed to order and usually dispatched within the production time shown on each product. Delivery typically takes 3–7 working days after dispatch depending on your PIN code. You'll receive tracking details by email (and WhatsApp if you opted in)."),
    "refund-policy": ("Cancellation and refund policy", "**Draft. Review before launch.**\n\nBecause every calendar is personalised, orders can be cancelled for a full refund only before printing starts. If your calendar arrives damaged or misprinted, contact us within 7 days with photos and we'll reprint or refund it. Refunds are returned to the original payment method within 5–7 working days."),
}

FAQS = [
    ("Can I design my calendar on my phone?", "Yes: the whole studio is built for phones. Upload photos from your gallery, pick a layout and add your dates without a computer.", "Designing", True),
    ("What photo quality do I need?", "Photos straight from a modern phone are perfect. We'll warn you if a photo is too small to print sharply at the size you've chosen.", "Designing", True),
    ("Can I add birthdays and anniversaries?", "Yes. Add as many personal dates as you like and choose how they're highlighted. Recurring dates appear on the right day automatically.", "Designing", True),
    ("Will I lose my design if I close the page?", "No. Your design saves automatically to your account (or this device until you log in) and you can continue on any device after logging in.", "Designing", False),
    ("How long does delivery take?", "Most orders are printed within 3–5 working days and delivered 3–7 days after dispatch.", "Orders", True),
    ("Do I need an account to start?", "No. You can design and add to cart as a guest. We'll ask for your mobile number (OTP) only at checkout.", "Orders", True),
    ("Are my photos private?", "Yes. Your photos are stored privately and only used to print your order. We never share or publish them without your permission.", "Privacy", True),
    ("Can I cancel my order?", "You can cancel for a full refund until printing starts. After that, each calendar is unique so we can't cancel, but we'll always fix print defects.", "Orders", False),
]

SECTIONS = [
    ("hero", "hero", "2027 COLLECTION · PERSONALIZED CALENDARS", "A year of memories.\nMade beautifully yours.",
     "Turn your favourite photographs, special dates and little moments into a calendar worth keeping. Thoughtfully designed, personally customized and made just for you.",
     "Create Your Calendar", "/create", "Explore Collections", "/products",
     {"badges": ["Personalize Every Page", "Proudly Made in India", "Preview Before You Order"]}),
    ("featured", "featured_products", "Collections", "Make Every Month Meaningful.",
     "Twelve months. Countless memories. Create something personal that makes every day a little more special.", "Explore Collections", "/products", "", "", {
        "collections": [
            {"title": "Wall Calendars", "body": "Your favourite moments, beautifully displayed.", "href": "/wall-calendars", "category": "wall-calendars"},
            {"title": "Desk Calendars", "body": "A little inspiration for every day.", "href": "/desk-calendars", "category": "desk-calendars"},
            {"title": "Family Calendars", "body": "Keep everyone's special moments together.", "href": "/family-calendars", "category": "family-calendars"},
            {"title": "The Signature Collection", "body": "Thoughtfully designed layouts for a more personal touch.", "href": "/templates", "category": ""},
        ]}),
    ("collections", "collections", "Template collections", "Start from a designer template", "Every template is fully editable, swap photos, fonts, colours and layouts.",
     "See all templates", "/templates", "", "", {}),
    ("how", "how_it_works", "How it works", "From camera roll to calendar in four steps", "", "Create Your Calendar", "/create", "", "", {
        "steps": [
            {"title": "Choose Your Style", "body": "Discover a design that feels like you."},
            {"title": "Add Your Memories", "body": "Upload your favourite photographs and personalize every detail."},
            {"title": "Preview Every Page", "body": "See your creation before placing your order."},
            {"title": "Made Just for You", "body": "We print and deliver your personalized creation to your doorstep."},
        ]}),
    ("showcase", "showcase", "Make it yours", "Every detail, personalised", "Change layouts month by month, crop and zoom photos, pick fonts and colours, and add a message for the whole family.",
     "Try the studio", "/create", "", "", {"points": ["12 unique months", "Your name on the cover", "Highlighted birthdays", "Monday or Sunday start"]}),
    ("bestsellers", "bestsellers", "Best sellers", "Customer favourites", "", "", "", "", "", {}),
    ("gifting", "gifting", "Gifting", "The gift they'll use every single day", "Grandparents, new parents, couples, teachers, a personalised calendar keeps your memories on their wall all year.",
     "Shop gifts", "/products?gift=1", "", "", {}),
    ("corporate", "corporate", "For businesses", "Corporate calendars with your brand", "Bulk orders with your logo, colours and company milestones. GST invoice included.",
     "Explore corporate calendars", "/products/corporate-calendar", "Contact us", "/contact", {}),
    ("testimonials", "testimonials", "Reviews", "Loved on walls across India", "", "", "", "", "", {}),
    ("faqs", "faqs", "FAQs", "Questions, answered", "", "All FAQs", "/faqs", "", "", {}),
    ("newsletter", "newsletter", "Stay in touch", "Get new templates and offers first", "No spam. Just new designs and seasonal offers.", "", "", "", "", {}),
]

NOTIFICATION_TEMPLATES = {
    "order_confirmation": ("Order {{ order_number }} confirmed: thank you, {{ customer_name }}!",
                           "order_confirmation", ["customer_name", "order_number", "payment_id", "total", "tracking_url"]),
    "payment_confirmation": ("Payment received for order {{ order_number }}", "payment_confirmation",
                             ["customer_name", "order_number", "payment_id", "total"]),
    "production_started": ("Your calendar is being printed ({{ order_number }})", "production_started", ["customer_name", "order_number", "tracking_url"]),
    "order_dispatched": ("Order {{ order_number }} has shipped", "order_dispatched", ["customer_name", "order_number", "courier", "awb", "tracking_url"]),
    "out_for_delivery": ("Order {{ order_number }} is out for delivery", "out_for_delivery", ["customer_name", "order_number", "courier", "tracking_url"]),
    "order_delivered": ("Order {{ order_number }} delivered", "order_delivered", ["customer_name", "order_number"]),
    "order_cancelled": ("Order {{ order_number }} cancelled", "order_cancelled", ["customer_name", "order_number", "total"]),
    "refund_update": ("Refund update for order {{ order_number }}", "refund_update", ["customer_name", "order_number", "total"]),
}

EMAIL_TEXT = """Hi {{ customer_name }},

{% if payment_id %}We've received your payment for order {{ order_number }}.{% else %}Update on your order {{ order_number }}.{% endif %}

Order: {{ order_number }}
{% if payment_id %}Payment ID: {{ payment_id }}
{% endif %}Products: {{ product_names }} ({{ calendar_types }})
Quantity: {{ quantity }}
Total paid: {{ total }}
Payment status: {{ payment_status }}
Order status: {{ order_status }}
{% if awb %}Courier: {{ courier }}: AWB {{ awb }}
{% endif %}
Track your order: {{ tracking_url }}

What's next: {{ next_steps }}

- {{ brand_name }}{% if support_email %} · {{ support_email }}{% endif %}
"""

EMAIL_HTML = """<!doctype html><html><body style="margin:0;background:#F6F1E9;font-family:Helvetica,Arial,sans-serif;color:#2B2620">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="100%" style="max-width:560px;background:#FFFFFF;border-radius:12px;overflow:hidden">
<tr><td style="padding:28px 32px 8px;font-family:Georgia,serif;font-size:22px">{{ brand_name }}</td></tr>
<tr><td style="padding:8px 32px 0;font-size:16px">Hi {{ customer_name }},</td></tr>
<tr><td style="padding:8px 32px 16px;font-size:15px;line-height:1.5">{{ next_steps }}</td></tr>
<tr><td style="padding:0 32px"><table role="presentation" width="100%" style="border-top:1px solid #EEE6DA;font-size:14px;line-height:1.8">
<tr><td style="color:#8A8075">Order</td><td align="right"><strong>{{ order_number }}</strong></td></tr>
{% if payment_id %}<tr><td style="color:#8A8075">Payment ID</td><td align="right">{{ payment_id }}</td></tr>{% endif %}
{% for item in items %}<tr><td>{{ item.name }} · {{ item.variant }} × {{ item.quantity }}</td><td align="right">₹{{ item.line_total }}</td></tr>{% endfor %}
<tr><td style="color:#8A8075">Total paid</td><td align="right"><strong>{{ total }}</strong></td></tr>
<tr><td style="color:#8A8075">Status</td><td align="right">{{ order_status }} · {{ payment_status }}</td></tr>
{% if awb %}<tr><td style="color:#8A8075">Courier</td><td align="right">{{ courier }} · {{ awb }}</td></tr>{% endif %}
</table></td></tr>
<tr><td style="padding:24px 32px"><a href="{{ tracking_url }}" style="display:inline-block;background:#2B2620;color:#FFFFFF;text-decoration:none;padding:12px 20px;border-radius:999px;font-size:14px">Track your order</a></td></tr>
<tr><td style="padding:0 32px 28px;font-size:12px;color:#8A8075">Questions? {% if support_email %}Email {{ support_email }}{% endif %}{% if support_phone %} or call {{ support_phone }}{% endif %}.</td></tr>
</table></td></tr></table></body></html>"""


def _font(family: str, size: int, weight: str = "normal"):
    path = font_file(family, weight)
    return ImageFont.truetype(str(path), size) if path else ImageFont.load_default()


def product_mockup(product: dict, index: int) -> bytes:
    """A simple, honest product mockup rendered from procedural art (dev seed only)."""
    size = 1200
    img = Image.new("RGB", (size, size), (246, 241, 233))
    landscape_fmt = product["variants"][0][3] > product["variants"][0][4]
    pw, ph = (900, 640) if landscape_fmt else (640, 900)
    px, py = (size - pw) // 2, (size - ph) // 2 - (20 if landscape_fmt else 0)
    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([px + 14, py + 22, px + pw + 14, py + ph + 22], fill=(60, 40, 20, 90))
    img.paste(shadow.filter(ImageFilter.GaussianBlur(18)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
    draw = ImageDraw.Draw(img)
    draw.rectangle([px, py, px + pw, py + ph], fill=(255, 253, 248))
    if landscape_fmt:
        photo_box = (px, py, px + pw // 2, py + ph)
        text_x, text_y, grid_w = px + pw // 2 + 40, py + 50, pw // 2 - 80
    else:
        photo_box = (px, py, px + pw, py + int(ph * 0.56))
        text_x, text_y, grid_w = px + 44, py + int(ph * 0.6), pw - 88
    photo = landscape(photo_box[2] - photo_box[0], photo_box[3] - photo_box[1], product["seed"] + index)
    img.paste(photo, photo_box[:2])
    title_font = _font("Playfair Display", 52 if not landscape_fmt else 46)
    draw.text((text_x, text_y), "January", fill=(43, 38, 32), font=title_font)
    draw.text((text_x + grid_w, text_y + 22), "2027", fill=(138, 128, 117), font=_font("Inter", 22), anchor="ra")
    gy = text_y + 90
    cell_w = grid_w / 7
    cell_h = 40 if not landscape_fmt else 62
    for c, label in enumerate(weekday_labels(1, "en", "short")):
        draw.text((text_x + c * cell_w + cell_w / 2, gy), label, fill=(138, 128, 117), font=_font("Inter", 16, "bold"), anchor="ma")
    for r, week in enumerate(month_grid(2027, 1, 1)):
        for c, cell in enumerate(week):
            if cell:
                color = (192, 100, 60) if cell.weekday == 0 else (43, 38, 32)
                draw.text((text_x + c * cell_w + cell_w / 2, gy + 36 + r * cell_h), str(cell.day), fill=color, font=_font("Inter", 22), anchor="ma")
    if not landscape_fmt:
        for i in range(9):
            x = px + 40 + i * (pw - 80) / 8
            draw.ellipse([x - 5, py - 12, x + 5, py + 4], outline=(120, 110, 100), width=3)
    else:
        draw.polygon([(px + 40, py + ph), (px + pw - 40, py + ph), (px + pw - 10, py + ph + 70), (px + 10, py + ph + 70)], fill=(196, 168, 128))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=86, optimize=True)
    return buf.getvalue()


class Command(BaseCommand):
    help = "Seed development data (catalogue, templates, CMS, notification templates, staff user)."

    def add_arguments(self, parser):
        parser.add_argument("--admin-phone", default="9999999999")
        parser.add_argument("--force-staging", action="store_true")
        parser.add_argument("--skip-images", action="store_true")

    @transaction.atomic
    def handle(self, *args, **opts):
        if settings.ENVIRONMENT not in ("development", "test") and not (opts["force_staging"] and settings.ENVIRONMENT == "staging"):
            raise CommandError("seed_dev only runs in development/test (use --force-staging for staging).")
        self.seed_site()
        cats = self.seed_categories()
        products = self.seed_products(cats, skip_images=opts["skip_images"])
        self.seed_templates(products)
        # launch line-up: desk calendars only (wall products are hidden, not deleted)
        from apps.catalog.desk_lineup import apply as apply_desk_lineup
        from apps.design_templates.models import TemplateCategory

        apply_desk_lineup(ProductCategory, Product, ProductVariant, Template, TemplateCategory)
        # launch formats: A5 Portrait + A5 Landscape on every desk product (idempotent)
        call_command("rollout_a5_formats", verbosity=0)
        # which products each template category is printed as (only categories with no choice yet)
        from apps.design_templates.compat import apply_default_mapping

        apply_default_mapping(TemplateCategory, Product)
        self.seed_holidays()
        self.seed_commerce()
        self.seed_cms()
        self.seed_notifications()
        self.seed_studio_resources()
        call_command("load_creative_assets")
        FulfillmentPartner.objects.get_or_create(name="Manual print partner (configure me)",
                                                 defaults={"is_default": True, "notes": "Replace with your printer's details and specs."})
        phone = "+91" + opts["admin_phone"][-10:]
        admin, _ = User.objects.get_or_create(phone=phone, defaults={"full_name": "Store Admin"})
        admin.is_staff, admin.is_superuser, admin.staff_role = True, True, "super_admin"
        admin.save()
        self.stdout.write(self.style.SUCCESS(f"Seed complete. Super admin phone: {phone} (log in with OTP)."))

    def seed_site(self):
        site = SiteSettings.load()
        # Move untouched installs from earlier default palettes to the ink & ember palette
        if (site.primary_color, site.accent_color, site.background_color) in [
            ("#2B2620", "#C0643C", "#FBF7F0"), ("#2A211B", "#8C5A2B", "#F7F3EC"), ("#0E1525", "#2F5BEA", "#FFFFFF"),
            ("#182B3A", "#35434B", "#F7F7F3"),
        ]:
            site.primary_color, site.accent_color, site.background_color = "#0C0C0C", "#FC3B00", "#FFFFFF"
            site.save()
        if not site.navigation or not site.footer_columns:
            site.navigation = site.navigation or DEFAULT_NAVIGATION
            site.footer_columns = site.footer_columns or DEFAULT_FOOTER_COLUMNS
            site.save()
        if site.brand_name == "Your Brand":
            site.brand_name = "Everfold"
            site.tagline = "Life, beautifully unfolded."
            site.support_email = ""  # entered in Settings; never ship a placeholder address
            site.announcement = "2027 calendars are here. Design yours in minutes"
            site.footer_text = "Life, beautifully unfolded."
            site.social_links = {"instagram": "", "facebook": "", "youtube": ""}
            site.save()

    def seed_categories(self) -> dict:
        out = {}
        for i, (slug, name, desc) in enumerate(CATEGORIES):
            # get_or_create: re-seeding never overwrites collection names, copy or visibility edited in the dashboard
            out[slug], _ = ProductCategory.objects.get_or_create(slug=slug, defaults={
                "name": name, "description": desc, "sort_order": i, "is_featured": slug in ("wall-calendars", "desk-calendars", "family-calendars")})
        return out

    def seed_products(self, cats, skip_images=False) -> dict:
        out = {}
        for i, p in enumerate(PRODUCTS):
            product, _ = Product.objects.update_or_create(
                slug=p["slug"],
                defaults={
                    "name": p["name"], "product_type": p["type"], "category": cats[p["category"]], "tagline": p["tagline"],
                    "description": f"{p['tagline']}. Design every month with your own photos and important dates, preview the full year, and we'll print it on {p['paper']}.",
                    "highlights": p["highlights"], "paper_type": p["paper"], "binding_type": p["binding"], "page_count": 13,
                    "is_featured": p["featured"], "is_bestseller": p["bestseller"], "is_gift_pick": p["gift"], "sort_order": i,
                    "seo_title": f"{p['name']} 2027: personalised with your photos",
                    "seo_description": f"Create a personalised 2027 {p['name'].lower()} with your photos and family dates. Designed on your phone, printed in India.",
                },
            )
            for j, (name, sku, fmt, w, h, safe, price, compare, cost, default) in enumerate(p["variants"]):
                ProductVariant.objects.update_or_create(
                    sku=sku,
                    defaults={"product": product, "name": name, "format_code": fmt, "width_mm": w, "height_mm": h, "bleed_mm": 3, "safe_margin_mm": safe,
                              "price": Decimal(price), "compare_at_price": Decimal(compare) if compare else None, "cost_price": Decimal(cost),
                              "is_default": default, "sort_order": j, "paper_type": p["paper"]},
                )
            if not skip_images and not product.images.exists():
                for k in range(2):
                    ProductImage.objects.create(product=product, alt_text=f"{p['name']} showing a photo month page",
                                                image=ContentFile(product_mockup(p, k), name=f"{p['slug']}-{k}.jpg"), sort_order=k)
            out[p["slug"]] = product
        for code, name, desc, price, cost, only in ADDONS:
            addon, _ = ProductAddOn.objects.update_or_create(code=code, defaults={"name": name, "description": desc, "price": Decimal(price),
                                                                                  "cost_price": Decimal(cost)})
            addon.products.set([out[s] for s in only] if only else list(out.values()))
        return out

    def seed_templates(self, products):
        data = json.loads((SEED_DIR / "templates.json").read_text(encoding="utf-8"))
        cat_names = {"minimal": "Minimal", "photo": "Photo", "family": "Family", "collage": "Collage", "modern": "Modern", "corporate": "Corporate",
                     "love": "Love & Couples"}
        for i, t in enumerate(data["templates"]):
            cat, _ = TemplateCategory.objects.get_or_create(slug=t["category"], defaults={"name": cat_names.get(t["category"]) or t.get("categoryName") or t["category"].title(),
                                                                                          "sort_order": i})
            template, created = Template.objects.update_or_create(
                slug=t["slug"],
                defaults={"name": t["name"], "category": cat, "description": t["description"], "format_code": t["formatCode"],
                          "is_featured": t["featured"], "sort_order": i, "tags": [t["preset"]]},
            )
            if template.current_version is None:
                publish_version(template, t["document"], notes="Seed template", allowed_fonts=t["fonts"], palette=t["palette"])
            if t["category"] == "corporate":
                template.products.set([products["corporate-calendar"]])

    def seed_holidays(self):
        # Government of India + Government of Kerala 2027 lists, checked against the official notifications
        from apps.calendars.data.holidays_2027 import load

        load(HolidaySet, Holiday)

    def seed_commerce(self):
        # launch shipping: flat ₹60 per order, free on more than 3 calendars
        ShippingRate.objects.update_or_create(name="Standard delivery", defaults={"min_subtotal": Decimal("0"), "rate": Decimal("60"), "priority": 100,
                                                                                   "estimated_days_min": 3, "estimated_days_max": 7})
        ShippingRate.objects.update_or_create(name="Free delivery (4+ calendars)", defaults={"min_subtotal": Decimal("0"), "min_items": 4, "rate": Decimal("0"),
                                                                                              "priority": 200, "estimated_days_min": 3, "estimated_days_max": 7})
        Discount.objects.update_or_create(name="Buy 3 or more: 10% off", defaults={"min_quantity": 3, "percent": Decimal("10")})
        Coupon.objects.update_or_create(code="WELCOME10", defaults={"description": "10% off your first calendar (dev sample)", "discount_type": "percent",
                                                                     "value": Decimal("10"), "max_discount": Decimal("300"), "per_customer_limit": 1})

    def seed_cms(self):
        for slug, (title, body) in PAGES.items():
            CMSPage.objects.get_or_create(slug=slug, defaults={"title": title, "body": body})
        for i, (q, a, cat, home) in enumerate(FAQS):
            FAQ.objects.get_or_create(question=q, defaults={"answer": a, "category": cat, "sort_order": i, "show_on_home": home})
        for i, (key, typ, eyebrow, title, subtitle, cta, href, cta2, href2, data) in enumerate(SECTIONS):
            section, created = HomepageSection.objects.get_or_create(
                key=key, defaults={"section_type": typ, "eyebrow": eyebrow, "title": title, "subtitle": subtitle, "cta_label": cta, "cta_href": href,
                                   "secondary_cta_label": cta2, "secondary_cta_href": href2, "data": data, "sort_order": i})
            if created and key in SECTION_COPY:  # fresh installs start with the launch copy
                for name, value in SECTION_COPY[key][1].items():
                    setattr(section, name, value)
                section.save()
        HomepageSection.objects.get_or_create(key=FINAL_CTA["key"], defaults={k: v for k, v in FINAL_CTA.items() if k != "key"})
        if not Testimonial.objects.exists():
            for i, (name, loc, quote) in enumerate([
                ("Sample review", "Kochi (placeholder)", "Replace these sample testimonials with real customer reviews from the admin dashboard."),
                ("Sample review", "Bengaluru (placeholder)", "Collect permission before publishing any customer's name, words or photos."),
                ("Sample review", "Pune (placeholder)", "Reviews are managed under CMS → Testimonials."),
            ]):
                # Hidden placeholders: only genuine, permitted customer reviews may be published.
                Testimonial.objects.create(name=name, location=loc, quote=quote, sort_order=i, is_active=False)

    def seed_studio_resources(self):
        from apps.design_templates.models import DesignResource

        path = Path(settings.REPO_ROOT) / "packages" / "design-core" / "src" / "studio" / "resources.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        groups = [("category", "categories", "id", "label"), ("font_combo", "fontCombos", "id", "name"), ("text_preset", "textPresets", "id", "name"),
                  ("palette", "palettes", "id", "name"), ("style", "styles", "id", "name"), ("frame", "frames", "id", "name"),
                  ("grid", "grids", "id", "name"), ("graphic", "graphics", "key", "name")]
        for kind, section, key_field, name_field in groups:
            for i, item in enumerate(data[section]):
                DesignResource.objects.update_or_create(kind=kind, key=item[key_field], defaults={
                    "name": item[name_field], "category": item.get("category", ""), "data": item, "is_builtin": True, "sort_order": i})

    def seed_notifications(self):
        for code, (subject, wa_name, params) in NOTIFICATION_TEMPLATES.items():
            NotificationTemplate.objects.get_or_create(code=code, channel="email", defaults={
                "name": f"{code} (email)", "subject": subject, "body_text": EMAIL_TEXT, "body_html": EMAIL_HTML})
            NotificationTemplate.objects.get_or_create(code=code, channel="whatsapp", defaults={
                "name": f"{code} (WhatsApp)", "body_text": "WhatsApp messages use the approved template configured below.",
                "whatsapp_template_name": wa_name, "whatsapp_language": "en", "whatsapp_params": params})
