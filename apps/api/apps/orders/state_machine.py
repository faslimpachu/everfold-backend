"""Order state machine. Every status change goes through `transition()`."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.audit.services import audit
from common.exceptions import DomainError

from .models import Order, OrderStatus as S, OrderStatusHistory

TRANSITIONS: dict[str, set[str]] = {
    S.PENDING_PAYMENT: {S.PAYMENT_CONFIRMED, S.CANCELLED},
    S.PAYMENT_CONFIRMED: {S.DESIGN_VALIDATION, S.CANCELLATION_REQUESTED, S.REFUND_REQUESTED},
    S.DESIGN_VALIDATION: {S.READY_FOR_PRINTING, S.CANCELLATION_REQUESTED, S.REFUND_REQUESTED},
    S.READY_FOR_PRINTING: {S.SENT_TO_PRINTER, S.DESIGN_VALIDATION, S.CANCELLATION_REQUESTED},
    S.SENT_TO_PRINTER: {S.PRINTING, S.READY_FOR_PRINTING},
    S.PRINTING: {S.QUALITY_CHECK},
    S.QUALITY_CHECK: {S.PACKED, S.PRINTING},
    S.PACKED: {S.DISPATCHED},
    S.DISPATCHED: {S.DELIVERED},
    S.DELIVERED: {S.REFUND_REQUESTED},
    S.CANCELLATION_REQUESTED: {S.CANCELLED, S.DESIGN_VALIDATION, S.READY_FOR_PRINTING},
    S.CANCELLED: {S.REFUND_REQUESTED},
    S.REFUND_REQUESTED: {S.REFUNDED, S.CANCELLED, S.DELIVERED},
    S.REFUNDED: set(),
}

# Only the payment service may confirm payment; staff cannot fake it.
SYSTEM_ONLY = {(S.PENDING_PAYMENT, S.PAYMENT_CONFIRMED)}
# States from which a customer may request cancellation (before printing starts)
CUSTOMER_CANCELLABLE = {S.PAYMENT_CONFIRMED, S.DESIGN_VALIDATION, S.READY_FOR_PRINTING}

STATUS_NOTIFICATIONS = {
    S.PRINTING: "production_started",
    S.DISPATCHED: "order_dispatched",
    S.DELIVERED: "order_delivered",
    S.REFUND_REQUESTED: "refund_update",
    S.REFUNDED: "refund_update",
    S.CANCELLED: "order_cancelled",  # only for paid orders (see transition)
}


def allowed_next(order: Order) -> list[str]:
    return sorted(TRANSITIONS.get(order.status, set()))


def transition(order: Order, to_status: str, *, actor=None, actor_type: str = "system", note: str = "", request=None,
               notify_channels: list[str] | None = None) -> Order:
    """notify_channels: None = every eligible channel; [] = do not notify the customer; else only those channels."""
    if to_status not in S.values:
        raise DomainError("Unknown status", code="invalid_status")
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        current = locked.status
        if to_status == current:
            return locked
        if to_status not in TRANSITIONS.get(current, set()):
            raise DomainError(f"Cannot move order from {S(current).label} to {S(to_status).label}.", code="invalid_transition")
        if (current, to_status) in SYSTEM_ONLY and actor_type != "system":
            raise DomainError("Payment can only be confirmed by the payment system.", code="system_only_transition")
        locked.status = to_status
        if to_status == S.CANCELLED:
            locked.cancelled_at = timezone.now()
        locked.save(update_fields=["status", "cancelled_at", "updated_at"])
        OrderStatusHistory.objects.create(order=locked, from_status=current, to_status=to_status, actor=actor, actor_type=actor_type, note=note[:500])
        audit("order.status_changed", locked, actor=actor, actor_type=actor_type, request=request,
              summary=f"{current} → {to_status}", changes={"from": current, "to": to_status, "note": note})
        code = STATUS_NOTIFICATIONS.get(to_status)
        if code == "order_cancelled" and locked.payment_status != "paid":
            code = None  # an unpaid order the customer abandoned: nothing to tell them
        if code and notify_channels != []:
            from apps.notifications.outbox import enqueue

            payload = {"template": code}
            if notify_channels is not None:
                payload["channels"] = list(notify_channels)
            enqueue("order.notify", "order", locked.pk, payload)
    order.status = locked.status
    return locked
