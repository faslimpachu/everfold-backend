"""
Payment orchestration. An order is marked paid ONLY by `mark_captured`, which runs after
the backend has confirmed the payment with the gateway (signature + server-side fetch,
webhook with verified signature, or reconciliation). It is idempotent and amount-checked.
"""
from __future__ import annotations

import logging
import uuid
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.audit.services import audit
from apps.cart.models import Coupon
from apps.orders.models import Order, OrderStatus, PaymentStatus
from apps.orders.services import clear_ordered_items_from_cart
from apps.orders.state_machine import transition
from common.exceptions import DomainError

from .gateways import GatewayError, GatewayPayment, get_gateway
from .models import Payment, PaymentEvent, Refund

logger = logging.getLogger(__name__)

SENSITIVE_PAYLOAD_KEYS = {"card", "vpa", "email", "contact", "bank_account", "token_id", "acquirer_data"}


def _sanitize(payload):
    if isinstance(payload, dict):
        return {k: ("[omitted]" if k in SENSITIVE_PAYLOAD_KEYS else _sanitize(v)) for k, v in payload.items()}
    if isinstance(payload, list):
        return [_sanitize(v) for v in payload]
    return payload


def record_event(*, provider: str, event_type: str, source: str, signature_valid: bool, payload: dict, payment: Payment | None = None,
                 event_id: str | None = None) -> tuple[PaymentEvent, bool]:
    """Returns (event, created). created=False means this event id was already seen (idempotency)."""
    event_id = event_id or f"{source}:{uuid.uuid4().hex}"
    try:
        with transaction.atomic():
            event = PaymentEvent.objects.create(provider=provider, event_id=event_id[:100], event_type=event_type[:60], source=source,
                                                signature_valid=signature_valid, payload=_sanitize(payload), payment=payment)
        return event, True
    except IntegrityError:
        return PaymentEvent.objects.get(event_id=event_id[:100]), False


def checkout_payload(order: Order, payment: Payment) -> dict:
    gateway = get_gateway(payment.provider)
    from apps.cms.models import SiteSettings

    site = SiteSettings.load()
    return {
        "provider": payment.provider,
        "key_id": gateway.public_key(),
        "provider_order_id": payment.provider_order_id,
        "amount": order.amount_paise,
        "currency": "INR",
        "name": site.brand_name,
        "description": f"Order {order.number}",
        "order_number": order.number,
        "prefill": {"name": order.customer_name, "email": order.email, "contact": order.phone},
        "test_mode": payment.provider == "mock",
    }


def initiate_payment(order: Order) -> Payment:
    if order.payment_status == PaymentStatus.PAID:
        raise DomainError("This order is already paid.", code="already_paid")
    if order.status != OrderStatus.PENDING_PAYMENT:
        raise DomainError("This order can no longer be paid.", code="not_payable")
    gateway = get_gateway()
    open_payment = order.payments.filter(status="created", provider=gateway.name, amount=order.total).first()
    if open_payment:
        return open_payment
    try:
        gw_order = gateway.create_order(order.amount_paise, receipt=order.number, notes={"order_number": order.number})
    except GatewayError as exc:
        logger.error("Payment order creation failed for %s: %s", order.number, exc)
        raise DomainError("Payment service is temporarily unavailable. Please try again.", code="gateway_unavailable", status_code=503) from exc
    if gw_order.amount_paise != order.amount_paise:
        raise DomainError("Payment amount mismatch.", code="amount_mismatch")
    payment = Payment.objects.create(order=order, provider=gateway.name, provider_order_id=gw_order.id, amount=order.total)
    record_event(provider=gateway.name, event_type="order.created", source="api", signature_valid=True, payment=payment,
                 payload={"provider_order_id": gw_order.id, "amount": gw_order.amount_paise})
    return payment


def mark_captured(payment: Payment, gw: GatewayPayment, *, source: str) -> Order:
    """Idempotently mark a payment captured and its order paid."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if payment.status == "captured" and order.payment_status == PaymentStatus.PAID:
            return order
        expected = order.amount_paise
        if gw.amount_paise != expected or gw.currency != "INR":
            payment.status = "review"
            payment.error_description = f"Amount mismatch: expected {expected}, got {gw.amount_paise} {gw.currency}"
            payment.save()
            Order.objects.filter(pk=order.pk).update(payment_status=PaymentStatus.REVIEW)
            audit("payment.amount_mismatch", payment, actor_type="system", changes={"expected": expected, "received": gw.amount_paise})
            logger.error("Payment amount mismatch on order %s", order.number)
            return order
        payment.status = "captured"
        payment.provider_payment_id = gw.id
        payment.method = gw.method[:30]
        payment.captured_at = timezone.now()
        payment.error_code = payment.error_description = ""
        payment.save()
        if order.payment_status == PaymentStatus.PAID:
            # A second successful payment for an already-paid order → flag for refund
            payment.status = "review"
            payment.error_description = "Duplicate payment for a paid order, refund required"
            payment.save()
            audit("payment.duplicate", payment, actor_type="system")
            return order
        order.payment_status = PaymentStatus.PAID
        order.paid_at = timezone.now()
        order.save(update_fields=["payment_status", "paid_at", "updated_at"])
        if order.coupon_code:
            Coupon.objects.filter(code=order.coupon_code).update(times_used=F("times_used") + 1)
        audit("payment.captured", payment, actor_type="system", summary=f"{order.number} paid via {source}",
              changes={"payment_id": gw.id, "amount_paise": gw.amount_paise, "source": source})
        if order.status == OrderStatus.PENDING_PAYMENT:
            transition(order, OrderStatus.PAYMENT_CONFIRMED, actor_type="system", note=f"Payment {gw.id} confirmed ({source})")
            transition(order, OrderStatus.DESIGN_VALIDATION, actor_type="system", note="Awaiting design review")
        elif order.status == OrderStatus.CANCELLED:
            transition(order, OrderStatus.REFUND_REQUESTED, actor_type="system", note="Payment received after cancellation, refund needed")
        clear_ordered_items_from_cart(order)
        from apps.notifications.outbox import enqueue

        enqueue("order.paid", "order", order.pk, {"payment_id": gw.id})
    return order


def mark_failed(payment: Payment, gw: GatewayPayment, *, source: str) -> None:
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status in ("captured", "refunded", "review"):
            return
        payment.status = "failed"
        payment.provider_payment_id = payment.provider_payment_id or gw.id
        payment.error_code = gw.error_code[:80]
        payment.error_description = gw.error_description[:255]
        payment.save()
        order = payment.order
        if order.payment_status == PaymentStatus.PENDING:
            Order.objects.filter(pk=order.pk).update(payment_status=PaymentStatus.FAILED)
        audit("payment.failed", payment, actor_type="system", changes={"source": source, "code": gw.error_code})


def confirm_with_gateway(payment: Payment, payment_id: str, *, source: str) -> Order:
    """Fetch the payment from the gateway (server-to-server) and act on its real status."""
    gateway = get_gateway(payment.provider)
    try:
        gw = gateway.fetch_payment(payment_id)
        if gw.order_id and gw.order_id != payment.provider_order_id:
            raise DomainError("Payment does not belong to this order.", code="payment_mismatch")
        if gw.status == "authorized":
            gw = gateway.capture(payment_id, payment.order.amount_paise)
    except GatewayError as exc:
        logger.warning("Could not confirm payment for %s yet: %s", payment.order.number, exc)
        # Webhook / reconciliation will finish the job; order stays pending.
        return payment.order
    if gw.status == "captured":
        return mark_captured(payment, gw, source=source)
    if gw.status == "failed":
        mark_failed(payment, gw, source=source)
    return Order.objects.get(pk=payment.order_id)


def verify_client_payment(user, provider_order_id: str, provider_payment_id: str, signature: str) -> Order:
    payment = Payment.objects.select_related("order").filter(provider_order_id=provider_order_id, order__user=user).first()
    if payment is None:
        raise DomainError("Payment not found.", code="not_found", status_code=404)
    gateway = get_gateway(payment.provider)
    valid = gateway.verify_payment_signature(provider_order_id, provider_payment_id, signature)
    record_event(provider=payment.provider, event_type="checkout.callback", source="client_verify", signature_valid=valid, payment=payment,
                 payload={"provider_order_id": provider_order_id, "provider_payment_id": provider_payment_id},
                 event_id=f"client:{provider_payment_id}"[:100])
    if not valid:
        audit("payment.signature_invalid", payment, actor=user, actor_type="customer")
        raise DomainError("We couldn't verify this payment. If money was debited it will be reconciled automatically.", code="invalid_signature")
    Payment.objects.filter(pk=payment.pk).update(signature_verified=True)
    return confirm_with_gateway(payment, provider_payment_id, source="client_verify")


def handle_webhook(body: bytes, signature: str, event_id: str, provider: str = "razorpay") -> tuple[int, str]:
    import json

    gateway = get_gateway(provider)
    valid = gateway.verify_webhook_signature(body, signature)
    try:
        data = json.loads(body.decode() or "{}")
    except (ValueError, UnicodeDecodeError):
        data = {}
    event_type = str(data.get("event", "unknown"))
    if not valid:
        record_event(provider=provider, event_type=event_type, source="webhook", signature_valid=False, payload={"event": event_type})
        return 400, "invalid signature"
    event_key = f"wh:{event_id}" if event_id else f"wh:{hashlib_sha(body)}"
    event, created = record_event(provider=provider, event_type=event_type, source="webhook", signature_valid=True, payload=data, event_id=event_key)
    if not created and event.processed_at:
        return 200, "duplicate"

    entity = (data.get("payload") or {}).get("payment", {}).get("entity") or {}
    order_entity = (data.get("payload") or {}).get("order", {}).get("entity") or {}
    provider_order_id = entity.get("order_id") or order_entity.get("id")
    payment = Payment.objects.filter(provider_order_id=provider_order_id).first() if provider_order_id else None
    try:
        if payment is not None:
            PaymentEvent.objects.filter(pk=event.pk).update(payment=payment)
            if event_type in ("payment.captured", "order.paid") and entity.get("id"):
                gw = GatewayPayment(id=entity["id"], order_id=provider_order_id, status="captured", amount_paise=int(entity.get("amount", 0)),
                                    currency=entity.get("currency", "INR"), method=entity.get("method") or "")
                mark_captured(payment, gw, source="webhook")
            elif event_type == "payment.authorized" and entity.get("id"):
                confirm_with_gateway(payment, entity["id"], source="webhook")
            elif event_type == "payment.failed" and entity.get("id"):
                gw = GatewayPayment(id=entity["id"], order_id=provider_order_id, status="failed", amount_paise=int(entity.get("amount", 0)),
                                    currency=entity.get("currency", "INR"), error_code=entity.get("error_code") or "",
                                    error_description=(entity.get("error_description") or "")[:255])
                mark_failed(payment, gw, source="webhook")
        if event_type.startswith("refund."):
            refund_entity = (data.get("payload") or {}).get("refund", {}).get("entity") or {}
            Refund.objects.filter(provider_refund_id=refund_entity.get("id", "-")).update(
                status="processed" if event_type == "refund.processed" else ("failed" if event_type == "refund.failed" else "pending")
            )
        PaymentEvent.objects.filter(pk=event.pk).update(processed_at=timezone.now())
    except Exception as exc:  # noqa: BLE001 - record and let the provider retry
        PaymentEvent.objects.filter(pk=event.pk).update(processing_error=str(exc)[:255])
        logger.exception("Webhook processing failed for event %s", event_key)
        return 500, "processing error"
    return 200, "ok"


def hashlib_sha(body: bytes) -> str:
    import hashlib

    return hashlib.sha256(body).hexdigest()


def reconcile_payment(payment: Payment) -> None:
    gateway = get_gateway(payment.provider)
    try:
        payments = gateway.fetch_order_payments(payment.provider_order_id)
    except GatewayError as exc:
        logger.warning("Reconciliation skipped for %s: %s", payment.provider_order_id, exc)
        return
    captured = next((p for p in payments if p.status == "captured"), None)
    if captured:
        record_event(provider=payment.provider, event_type="reconcile.captured", source="reconcile", signature_valid=True, payment=payment,
                     payload={"payment_id": captured.id}, event_id=f"reconcile:{captured.id}")
        mark_captured(payment, captured, source="reconcile")
        return
    authorized = next((p for p in payments if p.status == "authorized"), None)
    if authorized:
        confirm_with_gateway(payment, authorized.id, source="reconcile")
        return
    if payments and all(p.status == "failed" for p in payments):
        mark_failed(payment, payments[-1], source="reconcile")


@transaction.atomic
def refund_order(order: Order, amount: Decimal, reason: str, user) -> Refund:
    payment = order.payments.select_for_update().filter(status__in=["captured", "partially_refunded"]).first()
    if payment is None:
        raise DomainError("No captured payment to refund.", code="no_payment")
    remaining = payment.amount - payment.refunded_amount
    if amount <= 0 or amount > remaining:
        raise DomainError(f"Refund amount must be between ₹1 and ₹{remaining}.", code="invalid_amount")
    gateway = get_gateway(payment.provider)
    try:
        data = gateway.refund(payment.provider_payment_id, int(amount * 100), {"order_number": order.number, "reason": reason[:200]})
    except GatewayError as exc:
        raise DomainError("Refund could not be created at the payment provider.", code="refund_failed", status_code=502) from exc
    refund = Refund.objects.create(payment=payment, provider_refund_id=data.get("id", ""), amount=amount,
                                   status="processed" if data.get("status") == "processed" else "pending", reason=reason[:255], created_by=user)
    payment.refunded_amount += amount
    payment.status = "refunded" if payment.refunded_amount >= payment.amount else "partially_refunded"
    payment.save(update_fields=["refunded_amount", "status", "updated_at"])
    order.payment_status = PaymentStatus.REFUNDED if payment.status == "refunded" else PaymentStatus.PARTIALLY_REFUNDED
    order.save(update_fields=["payment_status", "updated_at"])
    audit("payment.refund", refund, actor=user, changes={"order": order.number, "amount": amount, "reason": reason})
    return refund
