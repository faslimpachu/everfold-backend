"""Dashboard metrics and business reports (computed from immutable order snapshots)."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cms.models import ContactMessage
from apps.orders.models import Order, OrderItem, OrderStatus, PaymentStatus
from apps.payments.models import Refund
from apps.shipping.models import Shipment
from common.permissions import StaffPermission

PAID = [PaymentStatus.PAID, PaymentStatus.PARTIALLY_REFUNDED, PaymentStatus.REFUNDED]
IN_PRODUCTION = [OrderStatus.READY_FOR_PRINTING, OrderStatus.SENT_TO_PRINTER, OrderStatus.PRINTING, OrderStatus.QUALITY_CHECK, OrderStatus.PACKED]


def _range(request) -> tuple[date, date]:
    today = timezone.localdate()
    try:
        start = date.fromisoformat(request.query_params.get("from", ""))
    except ValueError:
        start = today - timedelta(days=29)
    try:
        end = date.fromisoformat(request.query_params.get("to", ""))
    except ValueError:
        end = today
    return start, end


def _money(v) -> str:
    return str((v or Decimal("0")).quantize(Decimal("0.01")))


class DashboardView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "dashboard.view"

    def get(self, request):
        orders = Order.objects.all()
        paid = orders.filter(payment_status__in=PAID)
        start = timezone.localdate() - timedelta(days=29)
        trend = (
            paid.filter(paid_at__date__gte=start).annotate(day=TruncDate("paid_at")).values("day")
            .annotate(revenue=Sum("total"), orders=Count("id")).order_by("day")
        )
        by_day = {row["day"]: row for row in trend}
        series = []
        for i in range(30):
            d = start + timedelta(days=i)
            row = by_day.get(d)
            series.append({"date": d.isoformat(), "revenue": _money(row["revenue"]) if row else "0.00", "orders": row["orders"] if row else 0})
        recent = orders.order_by("-created_at")[:10]
        return Response({
            "totals": {
                "orders": orders.exclude(status=OrderStatus.PENDING_PAYMENT).count(),
                "sales": _money(paid.aggregate(s=Sum("total"))["s"]),
                "pending_payments": orders.filter(status=OrderStatus.PENDING_PAYMENT).count(),
                "paid_orders": paid.count(),
                "awaiting_validation": orders.filter(status=OrderStatus.DESIGN_VALIDATION).count(),
                "in_production": orders.filter(status__in=IN_PRODUCTION).count(),
                "dispatched": orders.filter(status=OrderStatus.DISPATCHED).count(),
                "needs_review": orders.filter(payment_status=PaymentStatus.REVIEW).count(),
                "cancellation_requests": orders.filter(status=OrderStatus.CANCELLATION_REQUESTED).count(),
                "new_messages": ContactMessage.objects.filter(handled=False).count(),
            },
            "revenue_trend": series,
            "recent_orders": [{"number": o.number, "customer_name": o.customer_name, "total": str(o.total), "status": o.status,
                               "status_label": o.get_status_display(), "payment_status": o.payment_status, "placed_at": o.placed_at} for o in recent],
        })


class ReportsView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "reports.view"

    def get(self, request):
        start, end = _range(request)
        paid = Order.objects.filter(payment_status__in=PAID, paid_at__date__gte=start, paid_at__date__lte=end)
        agg = paid.aggregate(revenue=Sum("total"), discounts=Sum("discount_total"), shipping=Sum("shipping_total"), count=Count("id"))
        count = agg["count"] or 0
        revenue = agg["revenue"] or Decimal("0")
        items = OrderItem.objects.filter(order__in=paid)
        production_cost = items.aggregate(c=Sum(F("unit_cost") * F("quantity")))["c"] or Decimal("0")
        shipping_cost = Shipment.objects.filter(order__in=paid).aggregate(c=Sum("shipping_cost"))["c"] or Decimal("0")
        refunds = Refund.objects.filter(payment__order__in=paid, status__in=["processed", "pending"]).aggregate(r=Sum("amount"))["r"] or Decimal("0")
        products = (
            items.values("product_name").annotate(units=Sum("quantity"), revenue=Sum("line_total"), cost=Sum(F("unit_cost") * F("quantity")))
            .order_by("-revenue")
        )
        all_orders = Order.objects.filter(placed_at__date__gte=start, placed_at__date__lte=end)
        status_counts = {row["status"]: row["n"] for row in all_orders.values("status").annotate(n=Count("id"))}
        net = revenue - refunds
        return Response({
            "range": {"from": start.isoformat(), "to": end.isoformat()},
            "orders": {"placed": all_orders.count(), "paid": count, "by_status": status_counts},
            "revenue": _money(revenue),
            "average_order_value": _money(revenue / count) if count else "0.00",
            "discounts": _money(agg["discounts"]),
            "shipping_charged": _money(agg["shipping"]),
            "shipping_costs": _money(shipping_cost),
            "refunds": _money(refunds),
            "production_costs": _money(production_cost),
            "contribution_margin": _money(net - production_cost - shipping_cost),
            "product_performance": [{"product": p["product_name"], "units": p["units"], "revenue": _money(p["revenue"]),
                                     "margin": _money((p["revenue"] or 0) - (p["cost"] or 0))} for p in products],
            "notes": "Revenue is GST-inclusive. Contribution margin = revenue − refunds − production cost − courier cost.",
        })


class IntegrationStatusView(APIView):
    """Shows which external services are configured. Nothing is reported live unless credentials exist."""

    permission_classes = [StaffPermission]
    required_permission = "settings.manage"
    read_permission = "dashboard.view"

    def get(self, request):
        from django.conf import settings

        from apps.accounts.sms import get_sms_provider
        from apps.notifications.providers import get_email_provider, get_whatsapp_provider
        from apps.payments.gateways import get_gateway
        from apps.shipping.services import get_carrier

        def status(provider_name: str, adapter_factory, test_names=("console", "mock", "manual")):
            try:
                adapter = adapter_factory()
                configured = adapter.is_configured()
            except Exception:  # noqa: BLE001
                configured = False
            mode = "test" if provider_name in test_names else ("live" if configured else "not_configured")
            return {"provider": provider_name, "configured": configured, "mode": mode}

        return Response({
            "environment": settings.ENVIRONMENT,
            "payments": status(settings.PAYMENT_PROVIDER, get_gateway),
            "sms": {**status(settings.SMS_PROVIDER, get_sms_provider), "otp_test_mode": settings.OTP_TEST_MODE},
            "email": status(settings.EMAIL_PROVIDER, get_email_provider),
            "whatsapp": status(settings.WHATSAPP_PROVIDER, get_whatsapp_provider),
            "shipping": status(settings.SHIPPING_PROVIDER, get_carrier),
            "storage": {"provider": settings.PRIVATE_STORAGE_BACKEND, "configured": settings.PRIVATE_STORAGE_BACKEND == "local" or bool(settings.S3_BUCKET),
                        "mode": "test" if settings.PRIVATE_STORAGE_BACKEND == "local" else "live"},
            "celery": {"eager": settings.CELERY_TASK_ALWAYS_EAGER},
            "complex_script_printing": settings.PRINT_COMPLEX_SCRIPT_SHAPING,
        })
