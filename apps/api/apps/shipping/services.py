"""Shipping abstraction: rate lookup (store-configured) and carrier adapters."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db.models import Q

from common.exceptions import DomainError

from .models import INDIAN_STATES, ShippingRate

logger = logging.getLogger(__name__)
PIN_RE = re.compile(r"^[1-9]\d{5}$")


def validate_pincode(pincode: str) -> str:
    value = (pincode or "").strip()
    if not PIN_RE.match(value):
        raise DomainError("Enter a valid 6-digit PIN code.", code="invalid_pincode")
    return value


def validate_state(state: str) -> str:
    match = next((s for s in INDIAN_STATES if s.lower() == (state or "").strip().lower()), None)
    if not match:
        raise DomainError("Select a valid state.", code="invalid_state")
    return match


@dataclass
class ShippingQuote:
    amount: Decimal
    name: str
    days_min: int
    days_max: int
    configured: bool


def quote_shipping(subtotal: Decimal, state: str | None = None, items: int = 0) -> ShippingQuote:
    rates = ShippingRate.objects.filter(is_active=True, min_subtotal__lte=subtotal, min_items__lte=items).filter(Q(max_subtotal__isnull=True) | Q(max_subtotal__gte=subtotal))
    for rate in rates:
        if not rate.states or (state and state in rate.states):
            return ShippingQuote(rate.rate, rate.name, rate.estimated_days_min, rate.estimated_days_max, True)
    # Never invent a price: without a configured rule checkout is blocked.
    return ShippingQuote(Decimal("0"), "", 0, 0, False)


class CarrierAdapter:
    name = "base"

    def is_configured(self) -> bool:
        return True

    def create_shipment(self, shipment) -> dict:  # pragma: no cover - interface
        raise NotImplementedError

    def fetch_tracking(self, shipment) -> list[dict]:  # pragma: no cover - interface
        raise NotImplementedError


class ManualCarrier(CarrierAdapter):
    """Staff book shipments with the courier and enter tracking details by hand."""

    name = "manual"

    def create_shipment(self, shipment) -> dict:
        return {}

    def fetch_tracking(self, shipment) -> list[dict]:
        return shipment.events


class ShiprocketCarrier(CarrierAdapter):
    """Shiprocket adapter skeleton. Requires credentials; not enabled until configured and tested."""

    name = "shiprocket"
    base = "https://apiv2.shiprocket.in/v1/external"

    def is_configured(self) -> bool:
        return bool(settings.SHIPROCKET_EMAIL and settings.SHIPROCKET_PASSWORD)

    def _token(self) -> str:
        import requests

        resp = requests.post(f"{self.base}/auth/login", json={"email": settings.SHIPROCKET_EMAIL, "password": settings.SHIPROCKET_PASSWORD}, timeout=15)
        resp.raise_for_status()
        return resp.json()["token"]

    def create_shipment(self, shipment) -> dict:
        if not self.is_configured():
            raise DomainError("Shiprocket is not configured.", code="carrier_not_configured")
        import requests

        order = shipment.order
        addr = order.address
        payload = {
            "order_id": order.number,
            "order_date": order.placed_at.strftime("%Y-%m-%d %H:%M"),
            "billing_customer_name": addr.full_name,
            "billing_address": addr.line1,
            "billing_address_2": addr.line2,
            "billing_city": addr.city,
            "billing_pincode": addr.pincode,
            "billing_state": addr.state,
            "billing_country": "India",
            "billing_email": order.email,
            "billing_phone": addr.phone[-10:],
            "shipping_is_billing": True,
            "order_items": [{"name": i.product_name, "sku": i.sku, "units": i.quantity, "selling_price": str(i.unit_price)} for i in order.items.all()],
            "payment_method": "Prepaid",
            "sub_total": str(order.total),
            "length": 35, "breadth": 25, "height": 3, "weight": 0.6,
        }
        resp = requests.post(f"{self.base}/orders/create/adhoc", json=payload, headers={"Authorization": f"Bearer {self._token()}"}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        return {"provider_reference": str(data.get("shipment_id", "")), "tracking_number": data.get("awb_code") or ""}

    def fetch_tracking(self, shipment) -> list[dict]:
        if not shipment.tracking_number:
            return []
        import requests

        resp = requests.get(f"{self.base}/courier/track/awb/{shipment.tracking_number}", headers={"Authorization": f"Bearer {self._token()}"}, timeout=15)
        resp.raise_for_status()
        activities = resp.json().get("tracking_data", {}).get("shipment_track_activities") or []
        return [{"at": a.get("date"), "status": a.get("activity"), "location": a.get("location")} for a in activities]


def get_carrier(name: str | None = None) -> CarrierAdapter:
    return {"manual": ManualCarrier, "shiprocket": ShiprocketCarrier}.get(name or settings.SHIPPING_PROVIDER, ManualCarrier)()
