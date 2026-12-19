from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from apps.accounts import views as accounts
from apps.calendars import views as calendars
from apps.cart import views as cart
from apps.catalog import views as catalog
from apps.cms import views as cms
from apps.design_templates import views as templates
from apps.design_templates import asset_views
from apps.designs import studio_views
from apps.designs import views as designs
from apps.orders import views as orders
from apps.payments import views as payments
from apps.shipping import views as shipping
from common import views as common

api = [
    path("health/", common.health_live),
    path("health/ready/", common.health_ready),
    # Vercel's rewrite forwards "/api/v1/media/<token>" with a "/" added (the "/api/v1/:path*/" rule matches it),
    # so both forms are served.
    re_path(r"^media/(?P<token>[^/]+)/?$", common.signed_media),
    # Auth & account
    path("auth/csrf/", accounts.CsrfView.as_view()),
    path("auth/otp/request/", accounts.OTPRequestView.as_view()),
    path("auth/otp/verify/", accounts.OTPVerifyView.as_view()),
    path("auth/google/", accounts.GoogleLoginView.as_view()),
    path("auth/staff/login/", accounts.StaffLoginView.as_view()),
    path("auth/staff/otp/request/", accounts.StaffOTPRequestView.as_view()),
    path("auth/staff/otp/verify/", accounts.StaffOTPVerifyView.as_view()),
    path("auth/logout/", accounts.LogoutView.as_view()),
    path("auth/me/", accounts.MeView.as_view()),
    path("auth/sessions/", accounts.SessionListView.as_view()),
    path("auth/sessions/revoke-all/", accounts.SessionRevokeView.as_view()),
    path("auth/sessions/<int:pk>/revoke/", accounts.SessionRevokeView.as_view()),
    path("addresses/", accounts.AddressListCreateView.as_view()),
    path("addresses/<int:pk>/", accounts.AddressDetailView.as_view()),
    # Content
    path("site/", cms.SiteView.as_view()),
    path("cms/home/", cms.HomeView.as_view()),
    path("cms/pages/", cms.PageListView.as_view()),
    path("cms/pages/<slug:slug>/", cms.PageView.as_view()),
    path("cms/faqs/", cms.FAQListView.as_view()),
    path("newsletter/", cms.NewsletterView.as_view()),
    path("contact/", cms.ContactView.as_view()),
    path("shipping/summary/", shipping.ShippingSummaryView.as_view()),
    # Catalogue
    path("catalog/formats/", catalog.FormatListView.as_view()),
    path("catalog/categories/", catalog.CategoryListView.as_view()),
    path("catalog/categories/<slug:slug>/", catalog.CategoryDetailView.as_view()),
    path("catalog/products/", catalog.ProductListView.as_view()),
    path("catalog/products/<slug:slug>/", catalog.ProductDetailView.as_view()),
    path("catalog/products/<slug:slug>/reviews/", catalog.ProductReviewsView.as_view()),
    path("templates/", templates.TemplateListView.as_view()),
    path("templates/categories/", templates.TemplateCategoryListView.as_view()),
    path("templates/<slug:slug>/", templates.TemplateDetailView.as_view()),
    path("templates/<slug:slug>/page/", templates.TemplatePageView.as_view()),
    path("calendars/holidays/", calendars.HolidayCalendarView.as_view()),
    path("calendars/holiday-sets/", calendars.HolidaySetListView.as_view()),
    path("calendars/holiday-sets/<int:pk>/", calendars.HolidaySetDetailView.as_view()),
    # Designs & uploads
    path("designs/", designs.DesignListCreateView.as_view()),
    path("designs/<uuid:design_id>/", designs.DesignDetailView.as_view()),
    path("designs/<uuid:design_id>/duplicate/", designs.DesignDuplicateView.as_view()),
    path("designs/<uuid:design_id>/versions/", designs.DesignVersionsView.as_view()),
    path("designs/<uuid:design_id>/versions/<int:version>/restore/", designs.DesignRestoreView.as_view()),
    path("designs/<uuid:design_id>/check/", designs.DesignCheckView.as_view()),
    path("designs/<uuid:design_id>/previews/", designs.DesignPreviewsView.as_view()),
    path("assets/", designs.AssetListCreateView.as_view()),
    path("studio/resources/", studio_views.StudioResourcesView.as_view()),
    path("studio/assets/collections/", asset_views.AssetCollectionsView.as_view()),
    path("studio/assets/", asset_views.AssetListView.as_view()),
    path("studio/assets/<slug:key>/used/", asset_views.AssetUsedView.as_view()),
    path("assets/<uuid:asset_id>/", designs.AssetDetailView.as_view()),
    # Cart, checkout, orders, payments
    path("cart/", cart.CartView.as_view()),
    path("cart/items/", cart.CartItemsView.as_view()),
    path("cart/items/<int:pk>/", cart.CartItemDetailView.as_view()),
    path("cart/coupon/", cart.CartCouponView.as_view()),
    path("checkout/", orders.CheckoutView.as_view()),
    path("orders/", orders.OrderListView.as_view()),
    path("orders/<str:number>/", orders.OrderDetailView.as_view()),
    path("orders/<str:number>/pay/", orders.OrderPayView.as_view()),
    path("orders/<str:number>/cancel/", orders.OrderCancelRequestView.as_view()),
    path("orders/<str:number>/invoice/", orders.OrderInvoiceView.as_view()),
    path("track/lookup/", orders.TrackLookupView.as_view()),
    path("track/<str:token>/", orders.TrackOrderView.as_view()),
    path("payments/verify/", payments.PaymentVerifyView.as_view()),
    path("payments/failure/", payments.PaymentFailureView.as_view()),
    path("payments/webhooks/razorpay/", payments.RazorpayWebhookView.as_view()),
    path("payments/mock/complete/", payments.MockPaymentView.as_view()),
    # Staff
    path("admin/", include("config.admin_api_urls")),
]

urlpatterns = [
    path("api/v1/", include(api)),
]
if settings.DJANGO_ADMIN_ENABLED:
    urlpatterns.append(path("django-admin/", admin.site.urls))

if settings.PUBLIC_STORAGE_BACKEND == "local":
    # Public catalogue/CMS images (never customer files: those live in private storage and use signed URLs).
    # Served in every environment so admin uploads work in production too; the storefront proxies /media/*.
    from django.views.decorators.cache import cache_control
    from django.views.decorators.http import require_safe

    public_media = require_safe(cache_control(public=True, max_age=settings.PUBLIC_MEDIA_CACHE_SECONDS)(serve))
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", public_media, {"document_root": settings.MEDIA_ROOT})]
