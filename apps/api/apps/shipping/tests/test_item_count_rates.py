from decimal import Decimal

import pytest

from apps.shipping.models import ShippingRate
from apps.shipping.services import quote_shipping


@pytest.mark.django_db
def test_free_delivery_from_four_calendars():
    ShippingRate.objects.all().update(is_active=False)
    ShippingRate.objects.create(name="Standard delivery", rate=Decimal("60"), priority=100)
    ShippingRate.objects.create(name="Free delivery (4+ calendars)", rate=Decimal("0"), min_items=4, priority=200)
    assert quote_shipping(Decimal("1347"), "Kerala", 3).amount == Decimal("60")
    assert quote_shipping(Decimal("1796"), "Kerala", 4).amount == Decimal("0")
    # quantity, not order value, decides: an expensive 1-calendar order still pays
    assert quote_shipping(Decimal("5000"), "Kerala", 1).amount == Decimal("60")


@pytest.mark.django_db
def test_public_summary(client):
    ShippingRate.objects.all().update(is_active=False)
    ShippingRate.objects.create(name="Standard delivery", rate=Decimal("60"), priority=100)
    ShippingRate.objects.create(name="Free delivery (4+ calendars)", rate=Decimal("0"), min_items=4, priority=200)
    data = client.get("/api/v1/shipping/summary/").json()
    assert data["flat"] == "60.00" and data["free_from_items"] == 4
