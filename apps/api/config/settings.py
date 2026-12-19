"""
Django settings. Everything environment-specific comes from environment variables
(see /.env.example). ENVIRONMENT selects development | staging | production | test.
"""
from __future__ import annotations

import mimetypes
import sys
from pathlib import Path

# Some platforms' MIME tables lack these; uploads to object storage take their Content-Type from here.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/avif", ".avif")

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from common.env import env_bool, env_int, env_list, env_str, load_env_file

BASE_DIR = Path(__file__).resolve().parent.parent
# Local secrets (git-ignored). Real environment variables take precedence; skipped in tests.
load_env_file(BASE_DIR / ".env")
REPO_ROOT = Path(env_str("REPO_ROOT", str(BASE_DIR.parent.parent)))

# Under pytest the default is "test": pytest-django imports these settings before conftest.py runs,
# so conftest's ENVIRONMENT=test arrives too late to be relied on.
ENVIRONMENT = env_str("ENVIRONMENT", "test" if "pytest" in sys.modules else "development")
IS_PRODUCTION = ENVIRONMENT == "production"
IS_TEST = ENVIRONMENT == "test"
# Launch scope: ordering, payments, customer login codes and customer notifications are postponed.
# On by default only for local development and tests; a staging/production server must opt in.
# Django's built-in admin logs in with a password only (no authenticator code), so it is not served outside
# development unless explicitly enabled. Staff use /staff/login and the dashboard.
DJANGO_ADMIN_ENABLED = env_bool("DJANGO_ADMIN_ENABLED", ENVIRONMENT == "development")
COMMERCE_ENABLED = env_bool("COMMERCE_ENABLED", ENVIRONMENT in ("development", "test"))
DEBUG = env_bool("DEBUG", ENVIRONMENT == "development")

SECRET_KEY = env_str("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if ENVIRONMENT in ("production", "staging"):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required outside development")
    SECRET_KEY = "dev-insecure-secret-key-change-me"  # noqa: S105 - development only

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", ["localhost", "127.0.0.1", "[::1]", "api", "testserver"])
SITE_URL = env_str("SITE_URL", "http://localhost:3000").rstrip("/")
API_URL = env_str("API_URL", "http://localhost:8000").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "corsheaders",
    "common",
    "apps.accounts",
    "apps.audit",
    "apps.cms",
    "apps.catalog",
    "apps.calendars",
    "apps.design_templates",
    "apps.designs",
    "apps.shipping",
    "apps.cart",
    "apps.orders",
    "apps.payments",
    "apps.notifications",
    "apps.fulfillment",
    "apps.analytics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "common.middleware.CommerceGateMiddleware",
    "common.middleware.GuestIdentityMiddleware",
    "common.middleware.RequestIdMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# --- Database -----------------------------------------------------------------
DATABASE_URL = env_str("DATABASE_URL", "")
if DATABASE_URL:
    DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=env_int("DB_CONN_MAX_AGE", 60), conn_health_checks=True)}
    # Behind a transaction-mode pooler (Neon "-pooler" host, PgBouncer) server-side cursors don't survive
    # between transactions: set DB_POOLED=true there.
    if env_bool("DB_POOLED", False):
        DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
else:
    if ENVIRONMENT in ("production", "staging"):
        raise ImproperlyConfigured("DATABASE_URL (PostgreSQL) is required outside development")
    # Development/test fallback only. The supported database is PostgreSQL.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "var" / "dev.sqlite3",
            # Concurrent dev requests (parallel uploads): wait for locks instead of failing.
            "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE", "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;"},
        }
    }
    (BASE_DIR / "var").mkdir(exist_ok=True)
if IS_PRODUCTION and "postgresql" not in DATABASES["default"]["ENGINE"]:
    raise ImproperlyConfigured("Production requires PostgreSQL")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Cache / Redis ------------------------------------------------------------
REDIS_URL = env_str("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    if ENVIRONMENT in ("production", "staging"):
        raise ImproperlyConfigured("REDIS_URL is required outside development (rate limiting, Celery)")
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "calendar-dev"}}

# --- Celery -------------------------------------------------------------------
CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", REDIS_URL or "memory://")
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", not REDIS_URL)
CELERY_TASK_EAGER_PROPAGATES = IS_TEST
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 15 * 60
CELERY_TASK_SOFT_TIME_LIMIT = 14 * 60
# A task whose worker dies mid-run (out of memory, redeploy) goes back on the queue instead of vanishing.
CELERY_TASK_REJECT_ON_WORKER_LOST = True
# Print PDFs (~350 MB peak each, measured) get their own queue so a render backlog never delays
# notifications; run that queue with concurrency 1. Workers restart after 50 tasks to release memory.
CELERY_TASK_DEFAULT_QUEUE = "default"
CELERY_TASK_ROUTES = {"apps.fulfillment.tasks.render_print_job": {"queue": "pdf"}}
CELERY_WORKER_MAX_TASKS_PER_CHILD = env_int("CELERY_WORKER_MAX_TASKS_PER_CHILD", 50)
CELERY_WORKER_MAX_MEMORY_PER_CHILD = env_int("CELERY_WORKER_MAX_MEMORY_PER_CHILD_KB", 900_000)
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 2 * 60 * 60}
CELERY_WORKER_SEND_TASK_EVENTS = True
CELERY_BEAT_SCHEDULE = {
    "process-outbox": {"task": "apps.notifications.tasks.process_outbox", "schedule": 30.0},
    "retry-notifications": {"task": "apps.notifications.tasks.retry_failed_notifications", "schedule": 300.0},
    "reconcile-payments": {"task": "apps.payments.tasks.reconcile_pending_payments", "schedule": 600.0},
    "purge-guest-data": {"task": "apps.designs.tasks.purge_expired_guest_assets", "schedule": 6 * 3600.0},
    "purge-order-media": {"task": "apps.orders.tasks.purge_expired_order_media", "schedule": 24 * 3600.0},
}
if not COMMERCE_ENABLED:
    # no orders, payments or customer messages while commerce is switched off (data retention still runs)
    CELERY_BEAT_SCHEDULE = {k: v for k, v in CELERY_BEAT_SCHEDULE.items() if k in ("purge-guest-data", "purge-order-media")}

# --- Auth / sessions ------------------------------------------------------------
AUTH_COOKIE_NAME = "sid"
GUEST_COOKIE_NAME = "gid"
AUTH_SESSION_DAYS = env_int("AUTH_SESSION_DAYS", 30)
STAFF_SESSION_HOURS = env_int("STAFF_SESSION_HOURS", 12)  # admin sign-ins expire sooner than shop sign-ins
# Require an authenticator app for every staff account (in addition to the WhatsApp code).
STAFF_REQUIRE_AUTHENTICATOR = env_bool("STAFF_REQUIRE_AUTHENTICATOR", False)
GUEST_COOKIE_DAYS = env_int("GUEST_COOKIE_DAYS", 90)
COOKIE_SECURE = env_bool("COOKIE_SECURE", ENVIRONMENT in ("production", "staging"))
COOKIE_DOMAIN = env_str("COOKIE_DOMAIN", "") or None
SESSION_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_SECURE = COOKIE_SECURE
CSRF_COOKIE_HTTPONLY = False  # SPA reads it and sends X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_DOMAIN = COOKIE_DOMAIN
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", [SITE_URL, "http://localhost:3000", "http://127.0.0.1:3000"])

# How customers sign in: google | phone (one-time code). Staff sign-in is separate and not affected.
GOOGLE_CLIENT_ID = env_str("GOOGLE_CLIENT_ID", "").strip()  # public value; no client secret is needed
CUSTOMER_LOGIN_METHODS = [m.lower() for m in env_list("CUSTOMER_LOGIN_METHODS", ["google", "phone"] if ENVIRONMENT in ("development", "test") else ["google"])]
if not CUSTOMER_LOGIN_METHODS or any(m not in ("google", "phone") for m in CUSTOMER_LOGIN_METHODS):
    raise ImproperlyConfigured("CUSTOMER_LOGIN_METHODS must list google and/or phone")
if GOOGLE_CLIENT_ID and not GOOGLE_CLIENT_ID.endswith(".apps.googleusercontent.com"):
    raise ImproperlyConfigured("GOOGLE_CLIENT_ID must be the OAuth client ID ending in .apps.googleusercontent.com")
GOOGLE_LOGIN_ENABLED = bool(GOOGLE_CLIENT_ID) and "google" in CUSTOMER_LOGIN_METHODS

OTP_LENGTH = 6
OTP_TTL_SECONDS = env_int("OTP_TTL_SECONDS", 300)
OTP_RESEND_COOLDOWN_SECONDS = env_int("OTP_RESEND_COOLDOWN_SECONDS", 30)
OTP_MAX_ATTEMPTS = env_int("OTP_MAX_ATTEMPTS", 5)
OTP_TEST_MODE = env_bool("OTP_TEST_MODE", ENVIRONMENT in ("development", "test"))
OTP_TEST_CODE = env_str("OTP_TEST_CODE", "123456")
# Hourly caps. Test mode (never allowed in production) uses higher defaults so repeated
# automated runs with the same seeded admin number are not locked out.
OTP_MAX_PER_PHONE_PER_HOUR = env_int("OTP_MAX_PER_PHONE_PER_HOUR", 100 if OTP_TEST_MODE else 5)
OTP_MAX_PER_IP_PER_HOUR = env_int("OTP_MAX_PER_IP_PER_HOUR", 500 if OTP_TEST_MODE else 20)
# Development only: numbers (e.g. seeded admin/test accounts) that keep the fixed test code when real codes are on.
OTP_TEST_NUMBERS = env_list("OTP_TEST_NUMBERS", [])
if IS_PRODUCTION and OTP_TEST_NUMBERS:
    raise ImproperlyConfigured("OTP_TEST_NUMBERS must be empty in production")
if IS_PRODUCTION and OTP_TEST_MODE:
    raise ImproperlyConfigured("OTP_TEST_MODE must be disabled in production")

PASSWORD_HASHERS = ["django.contrib.auth.hashers.PBKDF2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

# --- REST framework ---------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.CookieSessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # "format" is a real filter (template format codes), not a renderer switch: the API only speaks JSON.
    "URL_FORMAT_OVERRIDE": None,
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "PAGE_SIZE": 24,
    "DEFAULT_THROTTLE_CLASSES": ["common.throttling.AnonRateThrottle", "common.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env_str("THROTTLE_ANON", "600/min"),
        "user": env_str("THROTTLE_USER", "1200/min"),
        "otp": "10/min",
        "staff_login": "10/min",
        "uploads": env_str("THROTTLE_UPLOADS", "120/hour"),
        "checkout": "30/min",
        "contact": "10/hour",
    },
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
}
if IS_TEST:
    REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", ["http://localhost:3000", "http://127.0.0.1:3000"])
CORS_ALLOW_CREDENTIALS = True

# --- Security headers -------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Client IP (rate limits, staff lockout, audit). X-Forwarded-For entries are added left to right by each proxy;
# only the last TRUSTED_PROXY_HOPS entries were written by infrastructure we control (Render/Railway/Caddy: 1).
# The storefront edge may instead pass the visitor's IP in X-Edge-Client-IP, trusted only with EDGE_PROXY_SECRET.
TRUSTED_PROXY_HOPS = env_int("TRUSTED_PROXY_HOPS", 0)
EDGE_PROXY_SECRET = env_str("EDGE_PROXY_SECRET", "")
if EDGE_PROXY_SECRET and len(EDGE_PROXY_SECRET) < 24:
    raise ImproperlyConfigured("EDGE_PROXY_SECRET must be at least 24 random characters")
if ENVIRONMENT in ("production", "staging"):
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/"]
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
# HSTS preload (security.W021) is a one-way commitment for the whole domain and its subdomains; decide it
# once the final domain is live. Until then the warning is acknowledged here so CI can fail on all others.
SILENCED_SYSTEM_CHECKS = [] if env_bool("SECURE_HSTS_PRELOAD", False) else ["security.W021"]
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# --- Storefront cache revalidation (see apps/cms/revalidation.py) ------------------------
# The Next.js storefront caches public data; on content changes we POST here so pages refresh at once.
STOREFRONT_REVALIDATE_URL = env_str(
    "STOREFRONT_REVALIDATE_URL", "http://127.0.0.1:3000/api/revalidate" if ENVIRONMENT == "development" else ""
)
STOREFRONT_REVALIDATE_SECRET = env_str(
    "STOREFRONT_REVALIDATE_SECRET", "dev-revalidate-secret" if ENVIRONMENT == "development" else ""
)
STOREFRONT_REVALIDATE_TIMEOUT = env_int("STOREFRONT_REVALIDATE_TIMEOUT", 3)
# second invalidation after this many seconds (catches storefront renders that were in flight; 0 = off)
STOREFRONT_REVALIDATE_SETTLE_SECONDS = env_int("STOREFRONT_REVALIDATE_SETTLE_SECONDS", 3)
if STOREFRONT_REVALIDATE_URL and ENVIRONMENT != "development" and len(STOREFRONT_REVALIDATE_SECRET) < 24:
    raise ImproperlyConfigured("STOREFRONT_REVALIDATE_SECRET (24+ random characters) is required when STOREFRONT_REVALIDATE_URL is set")

# --- Static & media -------------------------------------------------------------------
STATIC_URL = "/django-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
# Public media = catalogue/CMS images uploaded in the admin (non-sensitive). Customer files use PRIVATE storage.
#   local (default): files on PUBLIC_MEDIA_ROOT (a persistent volume), served by Django at /media/ in every
#                    environment (the storefront proxies /media/*). Fine for a single host.
#   s3:              a public-read bucket / CDN (PUBLIC_S3_BUCKET, PUBLIC_MEDIA_URL = CDN origin + "/").
PUBLIC_STORAGE_BACKEND = env_str("PUBLIC_STORAGE_BACKEND", "local")  # local | s3
MEDIA_URL = env_str("PUBLIC_MEDIA_URL", "/media/")
MEDIA_ROOT = Path(env_str("PUBLIC_MEDIA_ROOT", str(BASE_DIR / "var" / "public-media")))
PUBLIC_MEDIA_CACHE_SECONDS = env_int("PUBLIC_MEDIA_CACHE_SECONDS", 7 * 24 * 3600)
if PUBLIC_STORAGE_BACKEND == "s3":
    PUBLIC_S3_BUCKET = env_str("PUBLIC_S3_BUCKET", "")
    if not PUBLIC_S3_BUCKET:
        raise ImproperlyConfigured("PUBLIC_S3_BUCKET is required when PUBLIC_STORAGE_BACKEND=s3")
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": PUBLIC_S3_BUCKET,
            "region_name": env_str("S3_REGION", "ap-south-1"),
            "endpoint_url": env_str("PUBLIC_S3_ENDPOINT_URL", "") or env_str("S3_ENDPOINT_URL", "") or None,
            "access_key": env_str("PUBLIC_S3_ACCESS_KEY_ID", "") or env_str("S3_ACCESS_KEY_ID", ""),
            "secret_key": env_str("PUBLIC_S3_SECRET_ACCESS_KEY", "") or env_str("S3_SECRET_ACCESS_KEY", ""),
            "signature_version": "s3v4",
            "custom_domain": env_str("PUBLIC_MEDIA_CDN_DOMAIN", "") or None,  # e.g. media.everfold.in
            "querystring_auth": False,  # public objects: stable, cacheable URLs
            "file_overwrite": False,
            "default_acl": None,  # grant read via bucket policy, not object ACLs
            "object_parameters": {"CacheControl": f"public, max-age={PUBLIC_MEDIA_CACHE_SECONDS}"},
        },
    }
elif PUBLIC_STORAGE_BACKEND != "local":
    raise ImproperlyConfigured("PUBLIC_STORAGE_BACKEND must be 'local' or 's3'")

# Private object storage for customer photos, thumbnails and production PDFs.
PRIVATE_STORAGE_BACKEND = env_str("PRIVATE_STORAGE_BACKEND", "local")  # local | s3
PRIVATE_STORAGE_LOCAL_ROOT = Path(env_str("PRIVATE_STORAGE_LOCAL_ROOT", str(BASE_DIR / "var" / "private")))
S3_BUCKET = env_str("S3_BUCKET", "")
S3_REGION = env_str("S3_REGION", "ap-south-1")
S3_ENDPOINT_URL = env_str("S3_ENDPOINT_URL", "") or None
S3_ACCESS_KEY_ID = env_str("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = env_str("S3_SECRET_ACCESS_KEY", "")
# Server-side encryption header for private uploads. AWS: AES256. Cloudflare R2 encrypts every object at rest
# by itself; set S3_SERVER_SIDE_ENCRYPTION= (empty) if the provider rejects the header.
S3_SERVER_SIDE_ENCRYPTION = env_str("S3_SERVER_SIDE_ENCRYPTION", "AES256")
SIGNED_URL_TTL_SECONDS = env_int("SIGNED_URL_TTL_SECONDS", 3600)
if IS_PRODUCTION and PRIVATE_STORAGE_BACKEND != "s3":
    raise ImproperlyConfigured("Production requires PRIVATE_STORAGE_BACKEND=s3 (private bucket)")

UPLOAD_MAX_BYTES = env_int("UPLOAD_MAX_BYTES", 25 * 1024 * 1024)
UPLOAD_MAX_PIXELS = env_int("UPLOAD_MAX_PIXELS", 80_000_000)
# PNG/WebP can't be decoded at reduced scale (JPEG can), so they get a lower cap: ~+180 MB peak at 40 MP.
UPLOAD_MAX_PIXELS_LOSSLESS = env_int("UPLOAD_MAX_PIXELS_LOSSLESS", 40_000_000)
UPLOAD_MIN_DIMENSION = env_int("UPLOAD_MIN_DIMENSION", 300)
EDITOR_IMAGE_MAX_PX = env_int("EDITOR_IMAGE_MAX_PX", 1600)
THUMB_IMAGE_MAX_PX = env_int("THUMB_IMAGE_MAX_PX", 400)
GUEST_ASSET_RETENTION_DAYS = env_int("GUEST_ASSET_RETENTION_DAYS", 30)
ORDER_ASSET_RETENTION_DAYS = env_int("ORDER_ASSET_RETENTION_DAYS", 180)

# --- Design system / print ---------------------------------------------------------
FONT_MANIFEST = REPO_ROOT / "packages" / "design-core" / "src" / "fonts.json"
FONT_DIR = Path(env_str("FONT_DIR", str(REPO_ROOT / "assets" / "fonts")))
DESIGN_SCHEMA_PATH = BASE_DIR / "apps" / "designs" / "schema" / "design_document.schema.json"
PRINT_MIN_DPI_WARNING = env_int("PRINT_MIN_DPI_WARNING", 150)
PRINT_MIN_DPI_ERROR = env_int("PRINT_MIN_DPI_ERROR", 72)
PRINT_COMPLEX_SCRIPT_SHAPING = env_bool("PRINT_COMPLEX_SCRIPT_SHAPING", False)
CALENDAR_YEAR = env_int("CALENDAR_YEAR", 2027)

# --- Integrations (all replaceable adapters) ------------------------------------------
PAYMENT_PROVIDER = env_str("PAYMENT_PROVIDER", "mock")  # razorpay | mock
RAZORPAY_KEY_ID = env_str("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = env_str("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = env_str("RAZORPAY_WEBHOOK_SECRET", "")
MOCK_PAYMENT_SECRET = env_str("MOCK_PAYMENT_SECRET", "mock-payment-secret")
# Real payments are required only once ordering is switched on; until then every payment endpoint is closed.
if IS_PRODUCTION and COMMERCE_ENABLED and PAYMENT_PROVIDER != "razorpay":
    raise ImproperlyConfigured("Production with COMMERCE_ENABLED requires PAYMENT_PROVIDER=razorpay")

SMS_PROVIDER = env_str("SMS_PROVIDER", "console")  # console | msg91
MSG91_AUTH_KEY = env_str("MSG91_AUTH_KEY", "")
MSG91_OTP_TEMPLATE_ID = env_str("MSG91_OTP_TEMPLATE_ID", "")

EMAIL_PROVIDER = env_str("EMAIL_PROVIDER", "console")  # console | resend | smtp
if EMAIL_PROVIDER not in ("console", "resend", "smtp"):
    raise ImproperlyConfigured("EMAIL_PROVIDER must be console, resend or smtp")
RESEND_API_KEY = env_str("RESEND_API_KEY", "")
# Customer emails come from the care mailbox; replies go to the same address.
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "Everfold <care@everfolds.shop>")
EMAIL_REPLY_TO = env_str("EMAIL_REPLY_TO", "care@everfolds.shop")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_HOST = env_str("EMAIL_HOST", "")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env_str("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env_str("EMAIL_HOST_PASSWORD", "")
# Port 465 uses implicit SSL; 587 (default) uses STARTTLS. Exactly one of the two is on.
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", EMAIL_PORT == 465)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", not EMAIL_USE_SSL)
if EMAIL_USE_SSL and EMAIL_USE_TLS:
    raise ImproperlyConfigured("Set only one of EMAIL_USE_SSL (port 465) and EMAIL_USE_TLS (port 587)")
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 20)

WHATSAPP_PROVIDER = env_str("WHATSAPP_PROVIDER", "console")  # console | meta
WHATSAPP_PHONE_NUMBER_ID = env_str("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_ACCESS_TOKEN = env_str("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_API_VERSION = env_str("WHATSAPP_API_VERSION", "v21.0")
WHATSAPP_BUSINESS_ACCOUNT_ID = env_str("WHATSAPP_BUSINESS_ACCOUNT_ID", "")  # for managing templates
# template: approved templates (required for real customers). text: plain text, testing only; works only
# within 24 hours of the recipient messaging the business number.
WHATSAPP_MESSAGE_MODE = env_str("WHATSAPP_MESSAGE_MODE", "template")
if IS_PRODUCTION and WHATSAPP_MESSAGE_MODE != "template":
    raise ImproperlyConfigured("WHATSAPP_MESSAGE_MODE must be 'template' in production")
WHATSAPP_DEFAULT_COUNTRY_CODE = env_str("WHATSAPP_DEFAULT_COUNTRY_CODE", "91")  # added to 10-digit numbers
# Login codes. OTP_PROVIDER: console (dev) | msg91 (SMS) | whatsapp (Meta authentication template)
OTP_PROVIDER = env_str("OTP_PROVIDER", SMS_PROVIDER)
WHATSAPP_OTP_TEMPLATE = env_str("WHATSAPP_OTP_TEMPLATE", "")  # approved template, category Authentication
WHATSAPP_OTP_LANGUAGE = env_str("WHATSAPP_OTP_LANGUAGE", "en")
WHATSAPP_OTP_COPY_BUTTON = env_bool("WHATSAPP_OTP_COPY_BUTTON", True)  # template has a "Copy code" button
if IS_PRODUCTION and OTP_PROVIDER == "whatsapp" and WHATSAPP_PROVIDER != "meta":
    raise ImproperlyConfigured("OTP_PROVIDER=whatsapp needs WHATSAPP_PROVIDER=meta in production")

SHIPPING_PROVIDER = env_str("SHIPPING_PROVIDER", "manual")  # manual | shiprocket
SHIPROCKET_EMAIL = env_str("SHIPROCKET_EMAIL", "")
SHIPROCKET_PASSWORD = env_str("SHIPROCKET_PASSWORD", "")

NOTIFICATION_MAX_ATTEMPTS = env_int("NOTIFICATION_MAX_ATTEMPTS", 5)
# Customer message channels. Default: WhatsApp only, so every update (and the login code) goes to the one number the
# customer signs in with. Add "email" (NOTIFICATION_CHANNELS=whatsapp,email) to also send emails from DEFAULT_FROM_EMAIL.
NOTIFICATION_CHANNELS = [c.lower() for c in env_list("NOTIFICATION_CHANNELS", ["whatsapp"])]
if not NOTIFICATION_CHANNELS or any(c not in ("whatsapp", "email") for c in NOTIFICATION_CHANNELS):
    raise ImproperlyConfigured("NOTIFICATION_CHANNELS must list whatsapp and/or email")
# With email off, WhatsApp is the only way to reach customers, so order updates on WhatsApp are part of ordering
# (shown at checkout) rather than an optional extra.
WHATSAPP_UPDATES_REQUIRED = "email" not in NOTIFICATION_CHANNELS
if IS_PRODUCTION and COMMERCE_ENABLED and "email" in NOTIFICATION_CHANNELS and EMAIL_PROVIDER == "console":
    raise ImproperlyConfigured("Ordering is on in production: set EMAIL_PROVIDER to smtp or resend so order emails are really sent")
if IS_PRODUCTION and COMMERCE_ENABLED and "whatsapp" in NOTIFICATION_CHANNELS and WHATSAPP_PROVIDER != "meta":
    raise ImproperlyConfigured("Ordering is on in production: set WHATSAPP_PROVIDER=meta so order updates are really sent")
if IS_PRODUCTION and COMMERCE_ENABLED and not GOOGLE_LOGIN_ENABLED and "phone" not in CUSTOMER_LOGIN_METHODS:
    raise ImproperlyConfigured("Ordering is on in production: set GOOGLE_CLIENT_ID so customers can sign in")
ERROR_MONITORING_DSN = env_str("ERROR_MONITORING_DSN", "")

# --- Internationalisation -----------------------------------------------------------
LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# --- Logging -------------------------------------------------------------------------
LOG_LEVEL = env_str("LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "redact": {"()": "common.logging.RedactingFilter"},
        "request_id": {"()": "common.logging.RequestIdFilter"},
    },
    "formatters": {
        "json": {"()": "common.logging.JsonFormatter"},
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json" if ENVIRONMENT in ("production", "staging") else "plain",
            "filters": ["redact", "request_id"],
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {"django.request": {"level": "WARNING"}, "django.db.backends": {"level": "WARNING"}},
}
