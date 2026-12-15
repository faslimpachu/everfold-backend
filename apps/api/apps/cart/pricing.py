"""
Pricing engine: the single place prices are computed. Every amount shown at checkout
and stored on an order comes from here, using live backend catalogue data.

total = Σ(unit price + add-ons) × qty  − automatic discount − coupon discount + shipping
All monetary arithmetic uses Decimal rounded to paise.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Q
from django.utils import timezone

from apps.shipping.services import quote_shipping

from .models import Coupon, Discount

PAISE = Decimal("0.01")


def money(value) -> Decimal:
    return Decimal(value).quantize(PAISE, rounding=ROUND_HALF_UP)


@dataclass
class LineInput:
    key: str
    unit_price: Decimal
    addons: list[tuple[str, str, Decimal]]  # (code, name, price) per unit
    quantity: int


@dataclass
class PricedLine:
    key: str
    unit_price: Decimal
    addons_unit: Decimal
    quantity: int
    line_total: Decimal


@dataclass
class Quote:
    lines: list[PricedLine]
    subtotal: Decimal
    addons_total: Decimal
    item_count: int
    automatic_discount: Decimal
    automatic_discount_name: str
    coupon_code: str | None
    coupon_discount: Decimal
    coupon_error: str | None
    shipping: Decimal
    shipping_configured: bool
    shipping_name: str
    shipping_days: tuple[int, int]
    total: Decimal
    notes: list[str] = field(default_factory=list)

    @property
    def discount_total(self) -> Decimal:
        return self.automatic_discount + self.coupon_discount

    def as_dict(self) -> dict:
        return {
            "lines": [
                {"key": l.key, "unit_price": str(l.unit_price), "addons_unit": str(l.addons_unit), "quantity": l.quantity, "line_total": str(l.line_total)}
                for l in self.lines
            ],
            "subtotal": str(self.subtotal),
            "addons_total": str(self.addons_total),
            "item_count": self.item_count,
            "automatic_discount": str(self.automatic_discount),
            "automatic_discount_name": self.automatic_discount_name,
            "coupon_code": self.coupon_code,
            "coupon_discount": str(self.coupon_discount),
            "coupon_error": self.coupon_error,
            "discount_total": str(self.discount_total),
            "shipping": str(self.shipping),
            "shipping_configured": self.shipping_configured,
            "shipping_name": self.shipping_name,
            "shipping_days": list(self.shipping_days),
            "total": str(self.total),
            "currency": "INR",
        }


def _active_window(qs):
    now = timezone.now()
    return qs.filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now)).filter(Q(ends_at__isnull=True) | Q(ends_at__gte=now))


def coupon_problem(coupon: Coupon | None, merchandise: Decimal, user=None) -> str | None:
    if coupon is None:
        return None
    if not coupon.is_active or not _active_window(Coupon.objects.filter(pk=coupon.pk)).exists():
        return "This code has expired."
    if coupon.usage_limit is not None and coupon.times_used >= coupon.usage_limit:
        return "This code has reached its usage limit."
    if merchandise < coupon.min_subtotal:
        return f"Add items worth ₹{coupon.min_subtotal - merchandise:.0f} more to use this code."
    if user is not None and getattr(user, "is_authenticated", False):
        from apps.orders.models import Order

        used = Order.objects.filter(user=user, coupon_code=coupon.code, payment_status="paid").count()
        if used >= coupon.per_customer_limit:
            return "You've already used this code."
    return None


def calculate(lines: list[LineInput], *, coupon: Coupon | None = None, state: str | None = None, user=None) -> Quote:
    priced = []
    for line in lines:
        addons_unit = money(sum((a[2] for a in line.addons), Decimal("0")))
        priced.append(PricedLine(line.key, money(line.unit_price), addons_unit, line.quantity, money((line.unit_price + addons_unit) * line.quantity)))
    subtotal = money(sum((p.unit_price * p.quantity for p in priced), Decimal("0")))
    addons_total = money(sum((p.addons_unit * p.quantity for p in priced), Decimal("0")))
    merchandise = subtotal + addons_total
    qty = sum(p.quantity for p in priced)

    auto, auto_name = Decimal("0"), ""
    rule = _active_window(Discount.objects.filter(is_active=True, min_quantity__lte=qty)).order_by("-min_quantity", "-percent").first() if qty else None
    if rule:
        auto = money(merchandise * rule.percent / 100)
        auto_name = rule.name

    coupon_discount, coupon_error = Decimal("0"), coupon_problem(coupon, merchandise, user)
    after_auto = merchandise - auto
    if coupon is not None and coupon_error is None:
        if coupon.discount_type == "percent":
            coupon_discount = money(after_auto * min(coupon.value, Decimal("100")) / 100)
        else:
            coupon_discount = money(coupon.value)
        if coupon.max_discount is not None:
            coupon_discount = min(coupon_discount, coupon.max_discount)
        coupon_discount = min(coupon_discount, after_auto)

    discounted = merchandise - auto - coupon_discount
    ship = quote_shipping(discounted, state, qty) if priced else None
    shipping = money(ship.amount) if ship else Decimal("0.00")
    return Quote(
        lines=priced,
        subtotal=subtotal,
        addons_total=addons_total,
        item_count=qty,
        automatic_discount=auto,
        automatic_discount_name=auto_name,
        coupon_code=coupon.code if coupon else None,
        coupon_discount=coupon_discount,
        coupon_error=coupon_error,
        shipping=shipping,
        shipping_configured=bool(ship and ship.configured),
        shipping_name=ship.name if ship else "",
        shipping_days=(ship.days_min, ship.days_max) if ship else (0, 0),
        total=money(discounted + shipping),
    )
