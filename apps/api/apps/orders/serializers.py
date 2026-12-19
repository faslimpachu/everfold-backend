from __future__ import annotations

from rest_framework import serializers

from common.storage import private_storage

from .models import Order, OrderAddress, OrderItem, OrderStatusHistory


class CheckoutAddressSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=20)
    line1 = serializers.CharField(max_length=200)
    line2 = serializers.CharField(max_length=200, required=False, allow_blank=True)
    landmark = serializers.CharField(max_length=120, required=False, allow_blank=True)
    city = serializers.CharField(max_length=80)
    state = serializers.CharField(max_length=80)
    pincode = serializers.CharField(max_length=6)


class CheckoutSerializer(serializers.Serializer):
    idempotency_key = serializers.RegexField(r"^[A-Za-z0-9_-]{16,64}$")
    customer_name = serializers.CharField(max_length=120, min_length=2)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20)
    address = CheckoutAddressSerializer()
    delivery_instructions = serializers.CharField(max_length=300, required=False, allow_blank=True)
    whatsapp_opt_in = serializers.BooleanField(default=False)
    accept_terms = serializers.BooleanField()
    accept_rights = serializers.BooleanField()
    save_address = serializers.BooleanField(default=True)

    def validate(self, attrs):
        from django.conf import settings

        if "email" in settings.NOTIFICATION_CHANNELS and not attrs.get("email"):
            raise serializers.ValidationError({"email": ["Enter an email address for your order confirmation."]})
        if settings.WHATSAPP_UPDATES_REQUIRED:
            attrs["whatsapp_opt_in"] = True  # order updates are sent only on WhatsApp (shown at checkout)
        elif "whatsapp" not in settings.NOTIFICATION_CHANNELS:
            attrs["whatsapp_opt_in"] = False  # WhatsApp is switched off, so the customer was never asked
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    thumbnail_url = serializers.SerializerMethodField()
    design_id = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "product_type", "variant_name", "sku", "unit_price", "addons", "addons_unit", "quantity", "line_total",
                  "design_title", "design_id", "thumbnail_url"]

    def get_thumbnail_url(self, obj):
        return private_storage().signed_url(obj.thumbnail_key) if obj.thumbnail_key else None

    def get_design_id(self, obj):
        return str(obj.design.public_id) if obj.design_id and obj.design else None


class OrderAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderAddress
        fields = ["full_name", "phone", "line1", "line2", "landmark", "city", "state", "pincode"]


class HistorySerializer(serializers.ModelSerializer):
    label = serializers.SerializerMethodField()

    class Meta:
        model = OrderStatusHistory
        fields = ["to_status", "label", "created_at"]

    def get_label(self, obj):
        from .models import OrderStatus

        return OrderStatus(obj.to_status).label if obj.to_status in OrderStatus.values else obj.to_status


class OrderListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display")
    payment_status_label = serializers.CharField(source="get_payment_status_display")
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["number", "status", "status_label", "payment_status", "payment_status_label", "total", "placed_at", "item_count"]

    def get_item_count(self, obj):
        return sum(i.quantity for i in obj.items.all())


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True)
    address = OrderAddressSerializer()
    history = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()
    shipments = serializers.SerializerMethodField()
    can_pay = serializers.SerializerMethodField()
    can_request_cancellation = serializers.SerializerMethodField()

    class Meta(OrderListSerializer.Meta):
        fields = [*OrderListSerializer.Meta.fields, "tracking_token", "customer_name", "email", "phone", "whatsapp_opt_in", "subtotal", "addons_total",
                  "discount_total", "shipping_total", "coupon_code", "pricing_breakdown", "delivery_instructions", "items", "address", "history",
                  "payment", "shipments", "expected_dispatch_date", "paid_at", "can_pay", "can_request_cancellation"]

    def get_history(self, obj):
        return HistorySerializer(obj.history.all(), many=True).data

    def get_payment(self, obj):
        p = obj.payments.filter(status__in=["captured", "refunded", "partially_refunded"]).first() or obj.payments.first()
        if not p:
            return None
        return {"status": p.status, "payment_id": p.provider_payment_id, "method": p.method, "captured_at": p.captured_at,
                "error": p.error_description if p.status == "failed" else ""}

    def get_shipments(self, obj):
        return [
            {"courier": s.courier_name, "tracking_number": s.tracking_number, "tracking_url": s.tracking_url, "status": s.get_status_display(),
             "dispatched_at": s.dispatched_at, "delivered_at": s.delivered_at, "events": s.events}
            for s in obj.shipments.all()
        ]

    def get_can_pay(self, obj):
        return obj.status == "pending_payment" and obj.payment_status != "paid"

    def get_can_request_cancellation(self, obj):
        from .state_machine import CUSTOMER_CANCELLABLE

        return obj.status in CUSTOMER_CANCELLABLE
