"""
Payment gateway adapters. Business logic talks only to `PaymentGateway`.

- RazorpayGateway: real Razorpay Orders/Payments/Refunds API (hosted Checkout).
- MockGateway: development/test only. Uses the SAME signature algorithm with a local
  secret so the full verify/webhook code path is exercised. Disabled in production.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

from common.exceptions import DomainError


class GatewayError(Exception):
    pass


@dataclass
class GatewayOrder:
    id: str
    amount_paise: int
    currency: str


@dataclass
class GatewayPayment:
    id: str
    order_id: str
    status: str  # created | authorized | captured | failed | refunded
    amount_paise: int
    currency: str
    method: str = ""
    error_code: str = ""
    error_description: str = ""


def hmac_sha256(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


class PaymentGateway:
    name = "base"

    def is_configured(self) -> bool:  # pragma: no cover - interface
        raise NotImplementedError

    def public_key(self) -> str:
        return ""

    def create_order(self, amount_paise: int, receipt: str, notes: dict) -> GatewayOrder:  # pragma: no cover
        raise NotImplementedError

    def fetch_payment(self, payment_id: str) -> GatewayPayment:  # pragma: no cover
        raise NotImplementedError

    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]:  # pragma: no cover
        raise NotImplementedError

    def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment:  # pragma: no cover
        raise NotImplementedError

    def refund(self, payment_id: str, amount_paise: int, notes: dict) -> dict:  # pragma: no cover
        raise NotImplementedError

    def signing_secret(self) -> str:  # pragma: no cover
        raise NotImplementedError

    def webhook_secret(self) -> str:  # pragma: no cover
        raise NotImplementedError

    def verify_payment_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        if not (order_id and payment_id and signature):
            return False
        expected = hmac_sha256(self.signing_secret(), f"{order_id}|{payment_id}".encode())
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, body: bytes, signature: str) -> bool:
        secret = self.webhook_secret()
        if not (secret and signature):
            return False
        return hmac.compare_digest(hmac_sha256(secret, body), signature)


def _parse_payment(data: dict) -> GatewayPayment:
    return GatewayPayment(
        id=data["id"], order_id=data.get("order_id") or "", status=data.get("status", ""), amount_paise=int(data.get("amount", 0)),
        currency=data.get("currency", "INR"), method=data.get("method") or "", error_code=data.get("error_code") or "",
        error_description=(data.get("error_description") or "")[:255],
    )


class RazorpayGateway(PaymentGateway):
    name = "razorpay"
    base = "https://api.razorpay.com/v1"

    def is_configured(self) -> bool:
        return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and settings.RAZORPAY_WEBHOOK_SECRET)

    def public_key(self) -> str:
        return settings.RAZORPAY_KEY_ID

    def signing_secret(self) -> str:
        return settings.RAZORPAY_KEY_SECRET

    def webhook_secret(self) -> str:
        return settings.RAZORPAY_WEBHOOK_SECRET

    def _request(self, method: str, path: str, **kwargs) -> dict:
        if not self.is_configured():
            raise GatewayError("Razorpay is not configured")
        try:
            resp = requests.request(method, f"{self.base}{path}", auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET), timeout=15, **kwargs)
        except requests.RequestException as exc:
            raise GatewayError("Razorpay unreachable") from exc
        if resp.status_code >= 400:
            try:
                desc = resp.json().get("error", {}).get("description", "")
            except ValueError:
                desc = ""
            raise GatewayError(f"Razorpay error {resp.status_code}: {desc}"[:255])
        return resp.json()

    def create_order(self, amount_paise: int, receipt: str, notes: dict) -> GatewayOrder:
        data = self._request("POST", "/orders", json={"amount": amount_paise, "currency": "INR", "receipt": receipt, "notes": notes, "payment_capture": 1})
        return GatewayOrder(id=data["id"], amount_paise=int(data["amount"]), currency=data["currency"])

    def fetch_payment(self, payment_id: str) -> GatewayPayment:
        return _parse_payment(self._request("GET", f"/payments/{payment_id}"))

    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]:
        data = self._request("GET", f"/orders/{order_id}/payments")
        return [_parse_payment(p) for p in data.get("items", [])]

    def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment:
        return _parse_payment(self._request("POST", f"/payments/{payment_id}/capture", json={"amount": amount_paise, "currency": "INR"}))

    def refund(self, payment_id: str, amount_paise: int, notes: dict) -> dict:
        return self._request("POST", f"/payments/{payment_id}/refund", json={"amount": amount_paise, "notes": notes})


class MockGateway(PaymentGateway):
    """Local simulator. State lives in the cache; never enabled in production."""

    name = "mock"

    def is_configured(self) -> bool:
        return not settings.IS_PRODUCTION

    def public_key(self) -> str:
        return "mock_key"

    def signing_secret(self) -> str:
        return settings.MOCK_PAYMENT_SECRET

    def webhook_secret(self) -> str:
        return settings.MOCK_PAYMENT_SECRET + ":webhook"

    def create_order(self, amount_paise: int, receipt: str, notes: dict) -> GatewayOrder:
        order_id = f"order_mock{secrets.token_hex(8)}"
        cache.set(f"mockpay:order:{order_id}", {"amount": amount_paise, "payments": []}, 86400 * 7)
        return GatewayOrder(id=order_id, amount_paise=amount_paise, currency="INR")

    def simulate(self, order_id: str, outcome: str) -> tuple[str, str]:
        """Create a simulated payment. Returns (payment_id, signature)."""
        order = cache.get(f"mockpay:order:{order_id}")
        if order is None:
            raise DomainError("Unknown mock order", code="not_found", status_code=404)
        payment_id = f"pay_mock{secrets.token_hex(8)}"
        status = "captured" if outcome == "success" else "failed"
        payment = {"id": payment_id, "order_id": order_id, "status": status, "amount": order["amount"], "currency": "INR", "method": "upi",
                   "error_code": "" if status == "captured" else "BAD_REQUEST_ERROR",
                   "error_description": "" if status == "captured" else "Payment declined by the (simulated) bank"}
        cache.set(f"mockpay:payment:{payment_id}", payment, 86400 * 7)
        order["payments"].append(payment_id)
        cache.set(f"mockpay:order:{order_id}", order, 86400 * 7)
        signature = hmac_sha256(self.signing_secret(), f"{order_id}|{payment_id}".encode())
        return payment_id, signature

    def fetch_payment(self, payment_id: str) -> GatewayPayment:
        data = cache.get(f"mockpay:payment:{payment_id}")
        if data is None:
            raise GatewayError("Unknown payment")
        return _parse_payment(data)

    def fetch_order_payments(self, order_id: str) -> list[GatewayPayment]:
        order = cache.get(f"mockpay:order:{order_id}") or {"payments": []}
        return [self.fetch_payment(pid) for pid in order["payments"]]

    def capture(self, payment_id: str, amount_paise: int) -> GatewayPayment:
        return self.fetch_payment(payment_id)

    def refund(self, payment_id: str, amount_paise: int, notes: dict) -> dict:
        return {"id": f"rfnd_mock{secrets.token_hex(6)}", "status": "processed", "amount": amount_paise}


def get_gateway(name: str | None = None) -> PaymentGateway:
    name = name or settings.PAYMENT_PROVIDER
    if name == "razorpay":
        return RazorpayGateway()
    if name == "mock":
        if settings.IS_PRODUCTION:
            raise GatewayError("Mock gateway is disabled in production")
        return MockGateway()
    raise GatewayError(f"Unknown payment provider {name}")
