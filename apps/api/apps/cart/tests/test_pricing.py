from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cart.models import Coupon, Discount
from apps.cart.pricing import LineInput, calculate
from apps.shipping.models import ShippingRate

pytestmark = pytest.mark.django_db


def line(price, qty=1, addons=()):
    return LineInput(key=str(price), unit_price=Decimal(price), addons=[(f"a{i}", "Add-on", Decimal(p)) for i, p in enumerate(addons)], quantity=qty)


@pytest.fixture
def value_bands():
    """Order-value shipping bands (₹79 below ₹999, free above) to exercise threshold logic."""
    ShippingRate.objects.all().update(is_active=False)
    ShippingRate.objects.create(name="Free above 999", min_subtotal=Decimal("999"), rate=Decimal("0"), priority=10)
    ShippingRate.objects.create(name="Standard", max_subtotal=Decimal("998.99"), rate=Decimal("79"), priority=5)


def test_launch_shipping_flat_60_and_free_from_four_calendars():
    """Seeded launch config: ₹60 per order, free on more than 3 calendars."""
    Discount.objects.all().update(is_active=False)
    assert calculate([line("449", 3)]).shipping == Decimal("60.00")
    four = calculate([line("449", 4)])
    assert four.shipping == Decimal("0.00") and four.total == Decimal("1796.00")


@pytest.mark.usefixtures("value_bands")
def test_basic_total_with_shipping_below_threshold():
    q = calculate([line("799")])
    assert q.subtotal == Decimal("799.00")
    assert q.shipping == Decimal("79.00")
    assert q.total == Decimal("878.00")
    assert q.shipping_configured


@pytest.mark.usefixtures("value_bands")
def test_free_shipping_above_threshold_and_addons():
    q = calculate([line("799", 1, ["149", "79"])])
    assert q.addons_total == Decimal("228.00")
    assert q.shipping == Decimal("0.00")
    assert q.total == Decimal("1027.00")


@pytest.mark.usefixtures("value_bands")
def test_quantity_discount_applies_automatically():
    q = calculate([line("599", 3)])
    assert q.automatic_discount == Decimal("179.70")
    assert q.total == Decimal("1617.30")


def test_coupon_percent_with_cap_and_min_subtotal():
    coupon = Coupon.objects.create(code="big", discount_type="percent", value=Decimal("50"), max_discount=Decimal("200"), min_subtotal=Decimal("500"))
    q = calculate([line("1499")], coupon=coupon)
    assert q.coupon_discount == Decimal("200.00")
    small = calculate([line("100")], coupon=coupon)
    assert small.coupon_error and small.coupon_discount == 0


def test_expired_coupon_rejected():
    coupon = Coupon.objects.create(code="old", discount_type="fixed", value=Decimal("100"), ends_at=timezone.now() - timezone.timedelta(days=1))
    assert calculate([line("799")], coupon=coupon).coupon_error == "This code has expired."


def test_no_shipping_rule_means_not_configured():
    ShippingRate.objects.all().update(is_active=False)
    q = calculate([line("799")])
    assert not q.shipping_configured


def test_discount_never_exceeds_total():
    Discount.objects.all().update(is_active=False)
    coupon = Coupon.objects.create(code="huge", discount_type="fixed", value=Decimal("5000"))
    q = calculate([line("799")], coupon=coupon)
    assert q.coupon_discount == Decimal("799.00")
    assert q.total == q.shipping


def test_paid_order_releases_its_coupon_from_the_cart():
    """Regression: a spent code stayed on the cart and blocked the next checkout with "You've already used this code"."""
    from apps.accounts.models import User
    from apps.cart.models import Cart
    from apps.orders.models import Order
    from apps.orders.services import clear_ordered_items_from_cart

    user = User.objects.create(phone="+919812300088")
    coupon = Coupon.objects.create(code="ONCE10", discount_type="percent", value=Decimal("10"), per_customer_limit=1)
    other = Coupon.objects.create(code="OTHER5", discount_type="percent", value=Decimal("5"))
    cart = Cart.objects.create(user=user, coupon=coupon)
    now = timezone.now()
    order = Order.objects.create(user=user, subtotal=Decimal("599"), total=Decimal("618.10"), coupon_code="ONCE10", customer_name="A",
                                 email="a@example.com", phone="9812300088", terms_accepted_at=now, rights_declaration_accepted_at=now,
                                 idempotency_key="k1", cart_fingerprint="f1", payment_status="paid")
    clear_ordered_items_from_cart(order)
    cart.refresh_from_db()
    assert cart.coupon is None
    # a different code the customer applied afterwards is left alone
    cart.coupon = other
    cart.save()
    clear_ordered_items_from_cart(order)
    cart.refresh_from_db()
    assert cart.coupon == other
