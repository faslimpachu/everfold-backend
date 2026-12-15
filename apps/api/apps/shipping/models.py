from __future__ import annotations

from decimal import Decimal

from django.db import models

from common.models import TimeStampedModel

INDIAN_STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
    "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh",
    "Uttarakhand", "West Bengal",
]


class ShippingRate(TimeStampedModel):
    """
    Store-configured shipping charges (what the customer pays). Matching picks the active
    rule with the highest priority whose state list (empty = all) and subtotal band match.
    """

    name = models.CharField(max_length=80)
    states = models.JSONField(default=list, blank=True, help_text="Empty = all states")
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    max_subtotal = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    min_items = models.PositiveSmallIntegerField(default=0, db_default=0, help_text="Applies from this many calendars in the order (0 = any)")
    rate = models.DecimalField(max_digits=10, decimal_places=2)
    estimated_days_min = models.PositiveSmallIntegerField(default=3)
    estimated_days_max = models.PositiveSmallIntegerField(default=7)
    priority = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-priority", "min_subtotal"]

    def __str__(self) -> str:
        return self.name


class Shipment(TimeStampedModel):
    STATUSES = [
        ("pending", "Pending"), ("created", "Created"), ("picked_up", "Picked up"), ("in_transit", "In transit"),
        ("out_for_delivery", "Out for delivery"), ("delivered", "Delivered"), ("returned", "Returned"), ("failed", "Failed"),
    ]
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="shipments")
    provider = models.CharField(max_length=30, default="manual")
    provider_reference = models.CharField(max_length=80, blank=True)
    courier_name = models.CharField(max_length=80, blank=True)
    tracking_number = models.CharField(max_length=80, blank=True)
    tracking_url = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="pending")
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"), help_text="Actual courier cost (reports)")
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    events = models.JSONField(default=list, blank=True, help_text="Tracking events reported by staff or the carrier")

    class Meta:
        ordering = ["-created_at"]
