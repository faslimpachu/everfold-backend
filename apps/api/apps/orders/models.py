from __future__ import annotations

import secrets
from decimal import Decimal

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel

MONEY = {"max_digits": 10, "decimal_places": 2}


class OrderStatus(models.TextChoices):
    PENDING_PAYMENT = "pending_payment", "Pending payment"
    PAYMENT_CONFIRMED = "payment_confirmed", "Payment confirmed"
    DESIGN_VALIDATION = "design_validation", "Design validation"
    READY_FOR_PRINTING = "ready_for_printing", "Ready for printing"
    SENT_TO_PRINTER = "sent_to_printer", "Sent to printing partner"
    PRINTING = "printing", "Printing in progress"
    QUALITY_CHECK = "quality_check", "Quality check"
    PACKED = "packed", "Packed"
    DISPATCHED = "dispatched", "Dispatched"
    DELIVERED = "delivered", "Delivered"
    CANCELLATION_REQUESTED = "cancellation_requested", "Cancellation requested"
    CANCELLED = "cancelled", "Cancelled"
    REFUND_REQUESTED = "refund_requested", "Refund requested"
    REFUNDED = "refunded", "Refunded"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PAID = "paid", "Paid"
    FAILED = "failed", "Failed"
    REFUNDED = "refunded", "Refunded"
    PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"
    REVIEW = "review", "Needs review"


def new_tracking_token() -> str:
    return secrets.token_urlsafe(24)


def new_order_number() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "CAL" + "".join(secrets.choice(alphabet) for _ in range(8))


class Order(TimeStampedModel):
    number = models.CharField(max_length=20, unique=True, default=new_order_number)
    tracking_token = models.CharField(max_length=64, unique=True, default=new_tracking_token)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=32, choices=OrderStatus.choices, default=OrderStatus.PENDING_PAYMENT, db_index=True)
    payment_status = models.CharField(max_length=24, choices=PaymentStatus.choices, default=PaymentStatus.PENDING, db_index=True)
    currency = models.CharField(max_length=3, default="INR")
    subtotal = models.DecimalField(**MONEY)
    addons_total = models.DecimalField(**MONEY, default=Decimal("0"))
    discount_total = models.DecimalField(**MONEY, default=Decimal("0"))
    shipping_total = models.DecimalField(**MONEY, default=Decimal("0"))
    total = models.DecimalField(**MONEY)
    pricing_breakdown = models.JSONField(default=dict)
    coupon_code = models.CharField(max_length=30, blank=True)
    customer_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)  # optional while customer messages go only by WhatsApp
    phone = models.CharField(max_length=15)
    whatsapp_opt_in = models.BooleanField(default=False)
    delivery_instructions = models.CharField(max_length=300, blank=True)
    terms_accepted_at = models.DateTimeField()
    rights_declaration_accepted_at = models.DateTimeField()
    policy_versions = models.JSONField(default=dict, null=True, blank=True, help_text="Policy versions in force when the customer accepted: {slug: version}")
    idempotency_key = models.CharField(max_length=64)
    cart_fingerprint = models.CharField(max_length=64, db_index=True)
    placed_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    expected_dispatch_date = models.DateField(null=True, blank=True)
    media_purged_at = models.DateTimeField(
        null=True, blank=True, help_text="When the photos, page previews and print files were deleted after the retention period")

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "idempotency_key"], name="unique_checkout_attempt")]
        indexes = [models.Index(fields=["status", "-created_at"]), models.Index(fields=["phone"]), models.Index(fields=["customer_name"])]

    def __str__(self) -> str:
        return self.number

    @property
    def amount_paise(self) -> int:
        return int((self.total * 100).to_integral_value())


class OrderItem(models.Model):
    """Immutable purchase snapshot: later catalogue/template edits never change it."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    design = models.ForeignKey("designs.Design", on_delete=models.SET_NULL, null=True, related_name="order_items")
    design_version = models.ForeignKey("designs.DesignVersion", on_delete=models.PROTECT, related_name="+")
    product_id_snapshot = models.IntegerField()
    product_name = models.CharField(max_length=120)
    product_type = models.CharField(max_length=32)
    variant_id_snapshot = models.IntegerField()
    variant_name = models.CharField(max_length=120)
    sku = models.CharField(max_length=60)
    print_spec = models.JSONField(default=dict, help_text="Page geometry + paper/binding at purchase time")
    unit_price = models.DecimalField(**MONEY)
    addons = models.JSONField(default=list)
    addons_unit = models.DecimalField(**MONEY, default=Decimal("0"))
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(**MONEY)
    unit_cost = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Production cost snapshot (reports)")
    design_title = models.CharField(max_length=120)
    thumbnail_key = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]


class OrderAddress(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="address")
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15)
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    landmark = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6)
    country = models.CharField(max_length=2, default="IN")


class OrderStatusHistory(models.Model):
    ACTORS = [("system", "System"), ("staff", "Staff"), ("customer", "Customer"), ("webhook", "Payment webhook")]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=32, blank=True)
    to_status = models.CharField(max_length=32)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    actor_type = models.CharField(max_length=16, choices=ACTORS, default="system")
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class OrderNote(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
