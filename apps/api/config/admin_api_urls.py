"""Staff API (/api/v1/admin/...). Every route is role-checked and sensitive writes are audited."""
from __future__ import annotations

from django.urls import path

from apps.catalog.admin_views import ProductFormatAdminViewSet
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.routers import DefaultRouter
from rest_framework.views import APIView

from apps.accounts import admin_views as accounts_admin
from apps.analytics.views import DashboardView, IntegrationStatusView, ReportsView
from apps.audit.models import AuditLog
from apps.calendars.models import Holiday, HolidaySet
from apps.cart.models import Coupon, Discount
from apps.catalog.models import Product, ProductAddOn, ProductCategory, ProductImage, ProductVariant, Review
from apps.cms.admin_views import CMSPageAdminViewSet
from apps.cms.models import FAQ, Banner, ContactMessage, HomepageSection, NewsletterSubscriber, SiteSettings, Testimonial
from apps.design_templates.admin_views import TemplateAdminViewSet
from apps.design_templates.models import DesignResource, CreativeAsset, TemplateCategory, TemplateImage
from apps.designs import studio_views
from apps.fulfillment.models import FulfillmentPartner, PrintJob
from apps.notifications.models import Notification, NotificationTemplate
from apps.orders import admin_views as orders_admin
from apps.shipping.models import ShippingRate
from common.admin_api import admin_viewset
from common.permissions import StaffPermission

# No browsable root index: it would list every admin endpoint name to anonymous visitors.
router = DefaultRouter(trailing_slash=True)
router.include_root_view = False
router.include_format_suffixes = False
router.register("categories", admin_viewset(ProductCategory, permission="products.manage", search=["name", "slug"]))
router.register("products", admin_viewset(Product, permission="products.manage", search=["name", "slug"], filters_=["category", "product_type", "is_active"],
                                          queryset=Product.objects.alive()))
router.register("product-formats", ProductFormatAdminViewSet, basename="product-formats")
router.register("variants", admin_viewset(ProductVariant, permission="products.manage", search=["name", "sku"], filters_=["product", "format"]))
router.register("addons", admin_viewset(ProductAddOn, permission="products.manage", search=["name", "code"]))
router.register("product-images", admin_viewset(ProductImage, permission="products.manage", filters_=["product"]))
router.register("reviews", admin_viewset(Review, permission="products.manage", filters_=["product", "is_approved"]))
router.register("template-categories", admin_viewset(TemplateCategory, permission="templates.manage"))
router.register("templates", TemplateAdminViewSet)
router.register("template-images", admin_viewset(TemplateImage, permission="templates.manage", filters_=["template"]))
router.register("creative-assets", admin_viewset(CreativeAsset, permission="templates.manage", search=["name", "key", "style", "description"],
                                                 filters_=["collection", "status", "asset_type", "is_featured", "style"], read_only=["version", "usage_count"]))
router.register("design-resources", admin_viewset(DesignResource, permission="templates.manage", search=["name", "key", "category"],
                                                  filters_=["kind", "category", "is_active"]))
router.register("holiday-sets", admin_viewset(HolidaySet, permission="templates.manage", search=["name", "code", "region"], filters_=["year"]))
router.register("holidays", admin_viewset(Holiday, permission="templates.manage", filters_=["holiday_set"], ordering=["date"]))
router.register("sections", admin_viewset(HomepageSection, permission="cms.manage"))
router.register("banners", admin_viewset(Banner, permission="cms.manage"))
router.register("pages", CMSPageAdminViewSet, basename="cmspage")
router.register("faqs", admin_viewset(FAQ, permission="cms.manage", search=["question"]))
router.register("testimonials", admin_viewset(Testimonial, permission="cms.manage"))
router.register("contact-messages", admin_viewset(ContactMessage, permission="customers.manage", read_permission="customers.view",
                                                  filters_=["handled"]))
router.register("newsletter", admin_viewset(NewsletterSubscriber, permission="cms.manage", search=["email"]))
router.register("coupons", admin_viewset(Coupon, permission="coupons.manage", search=["code"], read_only=["times_used"]))
router.register("discounts", admin_viewset(Discount, permission="coupons.manage"))
router.register("shipping-rates", admin_viewset(ShippingRate, permission="settings.manage", read_permission="shipping.manage"))
router.register("partners", admin_viewset(FulfillmentPartner, permission="fulfillment.manage", read_permission="fulfillment.view"))
router.register("print-jobs", admin_viewset(PrintJob, permission="fulfillment.manage", read_permission="fulfillment.view", filters_=["status", "order"],
                                            read_only=["pdf_key", "pdf_size", "preflight_report", "preflight_passed", "approved_by", "approved_at",
                                                       "order", "order_item", "status"],
                                            queryset=PrintJob.objects.select_related("order", "order_item", "partner")))
router.register("notification-templates", admin_viewset(NotificationTemplate, permission="settings.manage", read_permission="notifications.manage"))
router.register("notifications", admin_viewset(Notification, permission="notifications.manage", filters_=["status", "channel", "order"],
                                               exclude=["dedupe_key"]))
router.register("audit-logs", admin_viewset(AuditLog, permission="audit.view", search=["action", "object_type", "object_id", "summary"],
                                            filters_=["action", "object_type", "object_id"]))


class SiteSettingsAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ["id", "created_at"]

    def _check(self, fn, value):
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            fn(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value

    def validate_navigation(self, value):
        from apps.cms.links import validate_navigation

        return self._check(validate_navigation, value)

    def validate_footer_columns(self, value):
        from apps.cms.links import validate_footer_columns

        return self._check(validate_footer_columns, value)

    def validate_support_phone(self, value):
        from apps.cms.serializers import optional_indian_mobile

        return optional_indian_mobile(value)

    def validate_whatsapp_number(self, value):
        from apps.cms.serializers import optional_indian_mobile

        return optional_indian_mobile(value)

    def validate_header_cta_href(self, value):
        from apps.cms.links import validate_link

        return self._check(lambda v: validate_link(v, "Header button"), value) if value else value


class SiteSettingsAdminView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "cms.manage"

    def get(self, request):
        from apps.cms.policy_text import policy_details_missing

        site = SiteSettings.load()
        # seller details the policy pages still lack (shown as a notice in Admin > Settings)
        return Response({**SiteSettingsAdminSerializer(site).data, "policy_details_missing": policy_details_missing(site)})

    def put(self, request):
        from apps.audit.services import audit

        s = SiteSettingsAdminSerializer(SiteSettings.load(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        site = s.save()
        cleared = [f for f in ("logo", "favicon", "og_image") if str(request.data.get(f"{f}__clear", "")).lower() in ("1", "true")]
        for f in cleared:  # "Remove image" in the admin settings form
            setattr(site, f, "")
        if cleared:
            site.save(update_fields=cleared + ["updated_at"])
        audit("site_settings.updated", s.instance, request=request, changes={k: str(v)[:200] for k, v in request.data.items()})
        return Response(s.data)


urlpatterns = [
    path("dashboard/", DashboardView.as_view()),
    path("reports/", ReportsView.as_view()),
    path("integrations/", IntegrationStatusView.as_view()),
    path("site-settings/", SiteSettingsAdminView.as_view()),
    path("orders/", orders_admin.AdminOrderListView.as_view()),
    path("orders/<str:number>/", orders_admin.AdminOrderDetailView.as_view()),
    path("orders/<str:number>/transition/", orders_admin.AdminOrderTransitionView.as_view()),
    path("orders/<str:number>/notes/", orders_admin.AdminOrderNoteView.as_view()),
    path("orders/<str:number>/refund/", orders_admin.AdminOrderRefundView.as_view()),
    path("orders/<str:number>/notify/", orders_admin.AdminOrderNotifyView.as_view()),
    path("orders/<str:number>/print-files/", orders_admin.AdminGeneratePrintFilesView.as_view()),
    path("orders/<str:number>/shipments/", orders_admin.AdminShipmentCreateView.as_view()),
    path("shipments/<int:pk>/", orders_admin.AdminShipmentUpdateView.as_view()),
    path("print-jobs/<int:pk>/file/", orders_admin.AdminPrintJobView.as_view()),
    path("print-jobs/<int:pk>/update/", orders_admin.AdminPrintJobView.as_view()),
    path("print-jobs/<int:pk>/approve/", orders_admin.AdminPrintJobApproveView.as_view()),
    path("notifications/<int:pk>/retry/", orders_admin.AdminNotificationRetryView.as_view()),
    path("customers/", accounts_admin.AdminCustomerListView.as_view()),
    path("customers/<int:pk>/", accounts_admin.AdminCustomerDetailView.as_view()),
    path("customers/<int:pk>/support/", accounts_admin.AdminSupportCreateView.as_view()),
    path("staff/", accounts_admin.AdminStaffView.as_view()),
    path("studio/designs/", studio_views.StudioDesignListCreateView.as_view()),
    path("studio/designs/<uuid:design_id>/<str:action>/", studio_views.StudioDesignActionView.as_view()),
    path("studio/import/", studio_views.StudioImportView.as_view()),
    *router.urls,
]
