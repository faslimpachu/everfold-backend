from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .models import Notification, OutboxEvent
from .services import create_order_notifications, send_notification

logger = logging.getLogger(__name__)
MAX_OUTBOX_ATTEMPTS = 8


def _handle(event: OutboxEvent) -> None:
    from apps.orders.models import Order

    if event.event_type == "order.paid":
        order = Order.objects.get(pk=event.aggregate_id)
        for n in create_order_notifications(order, "order_confirmation"):
            send_notification_task.delay(n.pk)
        from apps.fulfillment.services import create_print_jobs

        for job in create_print_jobs(order):
            from apps.fulfillment.tasks import render_print_job

            render_print_job.delay(job.pk)
    elif event.event_type == "order.notify":
        order = Order.objects.get(pk=event.aggregate_id)
        for n in create_order_notifications(order, event.payload["template"], channels=event.payload.get("channels")):
            send_notification_task.delay(n.pk)
    else:
        raise ValueError(f"Unknown outbox event {event.event_type}")


@shared_task
def process_outbox_event(event_id: int) -> None:
    with transaction.atomic():
        event = OutboxEvent.objects.select_for_update(skip_locked=True).filter(pk=event_id, status="pending").first()
        if event is None:
            return
        event.attempts += 1
        try:
            _handle(event)
            event.status = "processed"
            event.processed_at = timezone.now()
            event.last_error = ""
        except Exception as exc:  # noqa: BLE001
            logger.exception("Outbox event %s failed", event.pk)
            event.last_error = f"{exc.__class__.__name__}: {exc}"[:500]
            if event.attempts >= MAX_OUTBOX_ATTEMPTS:
                event.status = "failed"
            else:
                event.available_at = timezone.now() + timedelta(minutes=2 ** event.attempts)
        event.save()


@shared_task
def process_outbox() -> int:
    ids = list(OutboxEvent.objects.filter(status="pending", available_at__lte=timezone.now()).values_list("pk", flat=True)[:100])
    for pk in ids:
        process_outbox_event(pk)
    return len(ids)


@shared_task
def send_notification_task(notification_id: int) -> None:
    notification = Notification.objects.filter(pk=notification_id).select_related("order").first()
    if notification:
        send_notification(notification)


@shared_task
def retry_failed_notifications() -> int:
    due = Notification.objects.filter(status="failed", next_retry_at__isnull=False, next_retry_at__lte=timezone.now())[:100]
    count = 0
    for n in due:
        send_notification(n)
        count += 1
    return count
