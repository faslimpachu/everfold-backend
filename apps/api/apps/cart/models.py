from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from common.models import TimeStampedModel


class Coupon(TimeStampedModel):
    TYPES = [("percent", "Percentage"), ("fixed", "Fixed amount")]
    code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=160, blank=True)
    discount_type = models.CharField(max_length=10, choices=TYPES)
    value = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    per_customer_limit = models.PositiveIntegerField(default=1)
    times_used = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.code


class Discount(TimeStampedModel):
    """Automatic promotion (no code), e.g. 10% off when buying 3+ calendars."""

    RULES = [("quantity_tier", "Quantity tier")]
    name = models.CharField(max_length=80)
    rule_type = models.CharField(max_length=20, choices=RULES, default="quantity_tier")
    min_quantity = models.PositiveIntegerField(default=2)
    percent = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("90"))])
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-min_quantity"]


class Cart(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="carts")
    guest_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user"], condition=Q(user__isnull=False), name="one_cart_per_user"),
            models.UniqueConstraint(fields=["guest_key"], condition=Q(user__isnull=True), name="one_cart_per_guest"),
        ]


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    design = models.ForeignKey("designs.Design", on_delete=models.CASCADE, related_name="cart_items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(50)])
    addons = models.ManyToManyField("catalog.ProductAddOn", blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [models.UniqueConstraint(fields=["cart", "design"], name="unique_design_in_cart")]
