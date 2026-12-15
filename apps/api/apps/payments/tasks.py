from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.orders.models import Order, OrderStatus
from apps.orders.state_machine import transition

from .models import Payment
from .services import reconcile_payment

UNPAID_ORDER_TTL = timedelta(hours=48)


@shared_task
def reconcile_pending_payments() -> int:
    """Catch payments whose browser callback and webhook were both lost (browser closed, outage)."""
    now = timezone.now()
    count = 0
    pending = Payment.objects.filter(status__in=["created", "authorized"], created_at__lt=now - timedelta(minutes=10),
                                     created_at__gt=now - timedelta(days=3))
    for payment in pending.select_related("order")[:200]:
        reconcile_payment(payment)
        count += 1
    # Expire orders that were never paid
    for order in Order.objects.filter(status=OrderStatus.PENDING_PAYMENT, created_at__lt=now - UNPAID_ORDER_TTL)[:200]:
        if not order.payments.filter(status__in=["captured", "authorized"]).exists():
            transition(order, OrderStatus.CANCELLED, actor_type="system", note="Not paid within 48 hours")
    return count
