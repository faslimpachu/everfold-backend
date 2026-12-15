from __future__ import annotations

from django.db import transaction

from .models import OutboxEvent

import logging

logger = logging.getLogger(__name__)


def enqueue(event_type: str, aggregate_type: str, aggregate_id, payload: dict | None = None) -> OutboxEvent:
    """Must be called inside the business transaction. Dispatch happens after commit."""
    event = OutboxEvent.objects.create(event_type=event_type, aggregate_type=aggregate_type, aggregate_id=str(aggregate_id), payload=payload or {})

    def _dispatch():
        from .tasks import process_outbox_event

        try:
            process_outbox_event.delay(event.pk)
        except Exception:  # noqa: BLE001 - the periodic sweep will pick it up
            logger.warning("Outbox dispatch deferred for event %s", event.pk, exc_info=True)

    transaction.on_commit(_dispatch)
    return event
