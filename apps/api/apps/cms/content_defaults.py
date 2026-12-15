"""Default storefront content: used by seed_dev for fresh installs and by the pre-launch data migration.

Everything here is editable afterwards in the dashboard (Content → Homepage sections, Settings → Navigation).
"""

DEFAULT_NAVIGATION = [
    {"label": "Home", "href": "/", "enabled": True},
    {"label": "Collections", "href": "/products", "enabled": True},
    {"label": "Templates", "href": "/templates", "enabled": True},
    {"label": "How It Works", "href": "/how-it-works", "enabled": True},
    {"label": "About Us", "href": "/about", "enabled": True},
    {"label": "Contact", "href": "/contact", "enabled": True},
]

DEFAULT_FOOTER_COLUMNS = [
    {"title": "Shop", "links": [
        {"label": "All desk calendars", "href": "/products"},
        {"label": "Family", "href": "/collections/family-desk-calendars"},
        {"label": "Couples", "href": "/collections/couple-desk-calendars"},
        {"label": "Corporate", "href": "/collections/corporate-desk-calendars"},
        {"label": "Premium gifts", "href": "/collections/premium-gift-desk-calendars"},
        {"label": "Designs", "href": "/templates"},
    ]},
    {"title": "Help", "links": [
        {"label": "How it works", "href": "/how-it-works"},
        {"label": "FAQs", "href": "/faqs"},
        {"label": "Track your order", "href": "/track"},
        {"label": "Contact us", "href": "/contact"},
        {"label": "About us", "href": "/about"},
    ]},
    {"title": "Policies", "links": [
        {"label": "Privacy policy", "href": "/privacy-policy"},
        {"label": "Terms and conditions", "href": "/terms"},
        {"label": "Shipping policy", "href": "/shipping-policy"},
        {"label": "Cancellation & refunds", "href": "/refund-policy"},
        {"label": "Cookie policy", "href": "/cookie-policy"},
        {"label": "Grievance redressal", "href": "/grievance-redressal"},
    ]},
]

# key → (original seed title it replaces, new field values)
SECTION_COPY = {
    "hero": ("A year of memories.\nMade beautifully yours.", {
        "eyebrow": "Personalised desk calendars · 2027",
        "title": "A year of memories.\nMade beautifully yours.",
        "subtitle": "Turn your favourite photographs and meaningful dates into a calendar worth keeping. "
                    "Thoughtfully designed, personally customised and made just for you.",
        "cta_label": "Create Your Calendar", "cta_href": "/create",
        "secondary_cta_label": "Explore Collections", "secondary_cta_href": "/products",
        "data": {"badges": ["Preview every page before you order", "Your photos stay private", "Delivered across India"]},
    }),
    "featured": ("Make Every Month Meaningful.", {
        "eyebrow": "Collections",
        "title": "Find the calendar that fits your year",
        "subtitle": "Desk calendars for families, couples, your own desk and your company, each with your photos and the dates that matter.",
        "cta_label": "All collections", "cta_href": "/products",
        "data": {},
    }),
    "collections": ("Start from a designer template", {
        "eyebrow": "Templates",
        "title": "Start with a design you love",
        "subtitle": "Every template stays fully editable, photos, fonts, colours and the layout of each month.",
        "cta_label": "Browse all templates", "cta_href": "/templates",
    }),
    "how": ("From camera roll to calendar in four steps", {
        "eyebrow": "How it works",
        "title": "From your camera roll to your desk",
        "cta_label": "Create Your Calendar", "cta_href": "/create",
        "data": {"steps": [
            {"title": "Choose a calendar and design", "body": "Pick a family, couple, personal or corporate desk calendar, then a design you like."},
            {"title": "Add your photos", "body": "Upload from your phone or computer. We place them; you can adjust any month."},
            {"title": "Mark the dates that matter", "body": "Birthdays, anniversaries and festivals appear on the right day."},
            {"title": "Preview, order, unwrap", "body": "Check all 13 pages, place your order, and we print and deliver it."},
        ]},
    }),
    "showcase": ("Every detail, personalised", {
        "eyebrow": "Why Everfold",
        "title": "Made to be looked at every day",
        "subtitle": "A desk calendar sits where you look a dozen times a day. We design it to hold your photographs well, "
                    "and print each one to order.",
        "cta_label": "Start designing", "cta_href": "/create",
        "data": {"points": ["A real preview of all 13 pages", "Your photos stay private", "Your dates on the right day", "Monday or Sunday week start"]},
    }),
    "bestsellers": ("Customer favourites", {
        "eyebrow": "Popular calendars",
        "title": "Our most-loved calendars",
        "subtitle": "Six favourite designs, ready for your photos and dates.",
        "cta_label": "See all designs", "cta_href": "/templates",
        # Shown in this order on the homepage (template slugs).
        "data": {"templates": ["everfold-golden-hours-a5-landscape", "everfold-little-chapters-a5-portrait",
                               "everfold-twelve-months-of-us-a5-portrait", "love-story-a5-portrait",
                               "modern-minimal-corner-inset-a5-portrait", "modern-minimal-corner-polaroid-a5-portrait"]},
    }),
    "gifting": ("The gift they'll use every single day", {
        "eyebrow": "Gifting",
        "title": "A gift that stays up all year",
        "subtitle": "For grandparents, new parents, couples and teachers, a calendar filled with your photos and the dates that matter to them.",
        "cta_label": "Find a gift", "cta_href": "/collections/premium-gift-desk-calendars",
    }),
    "corporate": ("Corporate calendars with your brand", {
        "eyebrow": "For businesses",
        "title": "Branded desk calendars for your team and clients",
        "subtitle": "Your logo, colours and company dates on every page. Tell us what you need and we'll help with bulk orders.",
        "cta_label": "Corporate calendar", "cta_href": "/products/corporate-calendar",
        "secondary_cta_label": "Talk to us", "secondary_cta_href": "/contact",
    }),
    "testimonials": ("Loved on desks across India", {
        "eyebrow": "Reviews",
        "title": "From our customers",
    }),
    "faqs": ("Questions, answered", {
        "eyebrow": "Questions",
        "title": "Before you begin",
    }),
    "newsletter": ("Get new templates and offers first", {
        "eyebrow": "Stay in touch",
        "title": "New templates, a few times a year",
        "subtitle": "Seasonal designs and the occasional offer. No daily emails.",
    }),
}

FINAL_CTA = {
    "key": "final-cta",
    "section_type": "final_cta",
    "eyebrow": "Your 2027",
    "title": "Twelve months of the people you love",
    "subtitle": "Start with a template, add your photos and dates, and preview every page before you order.",
    "cta_label": "Create Your Calendar",
    "cta_href": "/create",
    "secondary_cta_label": "Browse templates",
    "secondary_cta_href": "/templates",
    "sort_order": 50,
}


# Copy that changed when EVERFOLD became a desk-calendar brand: (section key, field) → (old default, new default).
# The migration only replaces a field that still holds the old default, so dashboard edits are never overwritten.
DESK_FOCUS_COPY = {
    ("hero", "eyebrow"): ("Personalised photo calendars · 2027", "Personalised desk calendars · 2027"),
    ("featured", "subtitle"): ("A wall calendar for the living room, a desk calendar for the workday, or a family planner with everyone's dates.",
                               SECTION_COPY["featured"][1]["subtitle"]),
    ("how", "title"): ("From your camera roll to your wall", "From your camera roll to your desk"),
    ("showcase", "subtitle"): ("A calendar hangs where your family passes a dozen times a day. We design it to hold your photographs well, "
                               "and print each one to order.", SECTION_COPY["showcase"][1]["subtitle"]),
    ("gifting", "cta_href"): ("/products?gift=1", "/collections/premium-gift-desk-calendars"),
    ("corporate", "title"): ("Branded calendars for your team and clients", "Branded desk calendars for your team and clients"),
}
OLD_SHOP_HREFS = {"/wall-calendars", "/family-calendars", "/desk-calendars"}
