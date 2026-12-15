from __future__ import annotations

from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from common.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.payments.services import checkout_payload, initiate_payment
from common.permissions import IsCustomer

from . import services
from .invoice import render_invoice_pdf
from .models import Order, OrderItem, OrderStatus
from .serializers import CheckoutSerializer, OrderDetailSerializer, OrderListSerializer
from .state_machine import CUSTOMER_CANCELLABLE, transition


def customer_orders(user):
    return Order.objects.filter(user=user).prefetch_related(Prefetch("items", queryset=OrderItem.objects.select_related("design")), "history",
                                                            "payments", "shipments").select_related("address")


class CheckoutView(APIView):
    permission_classes = [IsCustomer]
    throttle_scope = "checkout"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = CheckoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order, created = services.create_order_from_cart(request, s.validated_data)
        if created and s.validated_data.get("save_address"):
            a = order.address
            exists = Address.objects.alive().filter(user=request.user, line1=a.line1, pincode=a.pincode).exists()
            if not exists:
                Address.objects.create(user=request.user, full_name=a.full_name, phone=a.phone, line1=a.line1, line2=a.line2, landmark=a.landmark,
                                       city=a.city, state=a.state, pincode=a.pincode,
                                       is_default=not Address.objects.alive().filter(user=request.user).exists())
        payment = initiate_payment(order)
        return Response({"order_number": order.number, "payment": checkout_payload(order, payment)},
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class OrderListView(generics.ListAPIView):
    permission_classes = [IsCustomer]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return customer_orders(self.request.user)


class OrderDetailView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, number):
        order = get_object_or_404(customer_orders(request.user), number=number)
        return Response(OrderDetailSerializer(order).data)


class OrderPayView(APIView):
    """Secure payment retry: always re-uses the server-side order total."""

    permission_classes = [IsCustomer]

    def post(self, request, number):
        order = get_object_or_404(Order, number=number, user=request.user)
        payment = initiate_payment(order)
        return Response({"order_number": order.number, "payment": checkout_payload(order, payment)})


class OrderCancelRequestView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, number):
        order = get_object_or_404(Order, number=number, user=request.user)
        reason = str(request.data.get("reason", ""))[:300]
        if order.status == OrderStatus.PENDING_PAYMENT:
            transition(order, OrderStatus.CANCELLED, actor=request.user, actor_type="customer", note=reason or "Cancelled by customer before payment")
        elif order.status in CUSTOMER_CANCELLABLE:
            transition(order, OrderStatus.CANCELLATION_REQUESTED, actor=request.user, actor_type="customer", note=reason)
        else:
            from common.exceptions import DomainError

            raise DomainError("This order is already in production and can't be cancelled online. Please contact support.", code="not_cancellable")
        return Response(OrderDetailSerializer(get_object_or_404(customer_orders(request.user), pk=order.pk)).data)


class OrderInvoiceView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, number):
        order = get_object_or_404(customer_orders(request.user), number=number, payment_status__in=["paid", "refunded", "partially_refunded"])
        pdf = render_invoice_pdf(order)
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="invoice-{order.number}.pdf"'
        return response


class TrackOrderView(APIView):
    """Public tracking by unguessable token, exposes no address or contact details."""

    def get(self, request, token):
        order = get_object_or_404(Order.objects.prefetch_related("items", "history", "shipments"), tracking_token=token)
        data = OrderDetailSerializer(order).data
        public = {k: data[k] for k in ("number", "status", "status_label", "payment_status_label", "placed_at", "history", "shipments",
                                        "expected_dispatch_date", "item_count")}
        public["items"] = [{"product_name": i["product_name"], "variant_name": i["variant_name"], "quantity": i["quantity"]} for i in data["items"]]
        public["customer_first_name"] = order.customer_name.split(" ")[0]
        return Response(public)


class TrackLookupView(APIView):
    """Find an order by number + phone (both required) and return its tracking token."""

    throttle_scope = "otp"

    def get_throttles(self):
        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        from apps.accounts.services import normalize_phone

        number = str(request.data.get("order_number", "")).strip().upper()[:20]
        phone = normalize_phone(str(request.data.get("phone", "")))
        order = Order.objects.filter(number=number, phone=phone).first()
        if not order:
            from common.exceptions import DomainError

            raise DomainError("We couldn't find an order with those details.", code="not_found", status_code=404)
        return Response({"tracking_token": order.tracking_token})
