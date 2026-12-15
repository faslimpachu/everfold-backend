from __future__ import annotations

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.serializers import OrderDetailSerializer
from apps.orders.views import customer_orders
from common.permissions import IsCustomer

from . import services
from .gateways import MockGateway, get_gateway
from .models import Payment


class VerifySerializer(serializers.Serializer):
    provider_order_id = serializers.CharField(max_length=64)
    provider_payment_id = serializers.CharField(max_length=64)
    signature = serializers.CharField(max_length=128)


class PaymentVerifyView(APIView):
    """Browser callback after Checkout. Signature + server-side fetch; never trusted alone."""

    permission_classes = [IsCustomer]

    def post(self, request):
        s = VerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        order = services.verify_client_payment(request.user, **s.validated_data)
        order = customer_orders(request.user).get(pk=order.pk)
        return Response({"order": OrderDetailSerializer(order).data, "paid": order.payment_status == "paid"})


class PaymentFailureView(APIView):
    """Browser reports a failed/dismissed checkout. Recorded for audit; status comes from the gateway."""

    permission_classes = [IsCustomer]

    def post(self, request):
        provider_order_id = str(request.data.get("provider_order_id", ""))[:64]
        payment = get_object_or_404(Payment, provider_order_id=provider_order_id, order__user=request.user)
        services.record_event(provider=payment.provider, event_type="checkout.failed", source="client_verify", signature_valid=False,
                              payment=payment, payload={"reason": str(request.data.get("reason", ""))[:200],
                                                        "code": str(request.data.get("code", ""))[:80]})
        if request.data.get("provider_payment_id"):
            services.confirm_with_gateway(payment, str(request.data["provider_payment_id"])[:64], source="client_verify")
        return Response({"recorded": True})


class RazorpayWebhookView(APIView):
    authentication_classes: list = []
    permission_classes: list = []
    throttle_classes: list = []
    skip_csrf = True

    def post(self, request):
        status_code, message = services.handle_webhook(
            request.body, request.headers.get("X-Razorpay-Signature", ""), request.headers.get("X-Razorpay-Event-Id", ""), provider="razorpay",
        )
        return HttpResponse(message, status=status_code, content_type="text/plain")


class MockPaymentView(APIView):
    """TEST MODE ONLY: simulates the hosted checkout's success/failure result."""

    permission_classes = [IsCustomer]

    def post(self, request):
        if settings.IS_PRODUCTION or settings.PAYMENT_PROVIDER != "mock":
            raise Http404
        provider_order_id = str(request.data.get("provider_order_id", ""))[:64]
        outcome = "success" if request.data.get("outcome") == "success" else "failure"
        get_object_or_404(Payment, provider_order_id=provider_order_id, order__user=request.user, provider="mock")
        gateway = get_gateway("mock")
        assert isinstance(gateway, MockGateway)
        payment_id, signature = gateway.simulate(provider_order_id, outcome)
        result = {"provider_order_id": provider_order_id, "provider_payment_id": payment_id}
        if outcome == "success":
            result["signature"] = signature
        else:
            result["error"] = {"code": "BAD_REQUEST_ERROR", "description": "Payment declined by the (simulated) bank"}
        return Response(result)
