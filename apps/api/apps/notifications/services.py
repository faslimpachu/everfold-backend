from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.template import Context, Template
from django.utils import timezone

from apps.cms.models import SiteSettings

from .models import Notification, NotificationTemplate
from .providers import DeliveryError, get_email_provider, get_whatsapp_provider

logger = logging.getLogger(__name__)

NEXT_STEPS = {
    "order_confirmation": "We'll review your design and start printing within 1–2 working days. We'll message you when it ships.",
    "payment_confirmation": "Your payment is confirmed. We'll keep you updated as your calendar moves through production.",
    "production_started": "Your calendar is being printed. Next: quality check and packing.",
    "order_dispatched": "Your calendar is on its way. Use the tracking link to follow the delivery.",
    "out_for_delivery": "Your calendar is out for delivery today. Please keep your phone handy for the courier.",
    "order_delivered": "Your calendar has been delivered. We hope you love it!",
    "order_cancelled": "Your order has been cancelled. Any payment will be refunded to the original payment method.",
    "refund_update": "We've updated the refund on your order. Banks usually take 5–7 working days to credit it.",
}


def order_context(order, template_code: str) -> dict:
    from apps.orders.services import order_tracking_url

    site = SiteSettings.load()
    payment = order.payments.filter(status__in=["captured", "refunded", "partially_refunded"]).first()
    items = list(order.items.all())
    shipment = order.shipments.first() if hasattr(order, "shipments") else None
    return {
        "brand_name": site.brand_name,
        "support_email": site.support_email,
        "support_phone": site.support_phone,
        "customer_name": order.customer_name,
        "order_number": order.number,
        "payment_id": payment.provider_payment_id if payment else "",
        "product_names": ", ".join(i.product_name for i in items),
        "calendar_types": ", ".join(sorted({i.variant_name for i in items})),
        "items": [{"name": i.product_name, "variant": i.variant_name, "quantity": i.quantity, "line_total": str(i.line_total)} for i in items],
        "quantity": sum(i.quantity for i in items),
        "total": f"₹{order.total:,.2f}",
        "payment_status": order.get_payment_status_display(),
        "order_status": order.get_status_display(),
        "tracking_url": order_tracking_url(order),
        "courier": shipment.courier_name if shipment else "",
        "awb": shipment.tracking_number if shipment else "",
        "next_steps": NEXT_STEPS.get(template_code, ""),
    }


def render(template_str: str, context: dict) -> str:
    return Template(template_str).render(Context(context, autoescape=True))


def render_plain(template_str: str, context: dict) -> str:
    return Template(template_str).render(Context(context, autoescape=False))


ALL_CHANNELS = ("email", "whatsapp")


def eligible_channels(order) -> dict[str, str]:
    """Channels this order's customer can be reached on: {channel: recipient}. Only channels switched on in
    NOTIFICATION_CHANNELS count. WhatsApp needs the customer's opt-in, unless it is the only channel (then it is part of ordering)."""
    enabled = settings.NOTIFICATION_CHANNELS
    channels = {}
    if "email" in enabled and order.email:
        channels["email"] = order.email
    # WhatsApp goes to the number the customer verified at sign-in (their WhatsApp login code), not a number typed at checkout.
    whatsapp_to = (order.user.phone if order.user_id and order.user.phone else "") or order.phone
    if "whatsapp" in enabled and whatsapp_to and (order.whatsapp_opt_in or settings.WHATSAPP_UPDATES_REQUIRED):
        channels["whatsapp"] = whatsapp_to
    return channels


def parse_channels(value) -> list[str] | None:
    """Staff channel choice -> list of channels. None/''/'all'/'both' = every channel; 'none' = no channel."""
    if value in (None, "", "all", "both"):
        return list(ALL_CHANNELS)
    if value == "none":
        return []
    items = value if isinstance(value, (list, tuple)) else str(value).split(",")
    chosen = [str(c).strip().lower() for c in items if str(c).strip()]
    unknown = [c for c in chosen if c not in ALL_CHANNELS]
    if unknown:
        from common.exceptions import DomainError

        raise DomainError(f"Unknown notification channel: {', '.join(unknown)}.", code="invalid_channel")
    return [c for c in ALL_CHANNELS if c in chosen]


def create_order_notifications(order, template_code: str, *, force: bool = False, channels: list[str] | None = None) -> list[Notification]:
    """Create one notification per eligible (and, when given, selected) channel. dedupe_key prevents duplicates from retried events."""
    created = []
    for channel, recipient in eligible_channels(order).items():
        if channels is not None and channel not in channels:
            continue
        dedupe = None if force else f"{order.pk}:{template_code}:{channel}:{order.status}"
        try:
            with transaction.atomic():
                created.append(Notification.objects.create(order=order, user=order.user, template_code=template_code, channel=channel,
                                                           recipient=recipient, dedupe_key=dedupe))
        except IntegrityError:
            continue
    return created


def send_notification(notification: Notification) -> Notification:
    """Attempt delivery. Never raises: failures are recorded and retried independently per channel."""
    if notification.status in ("sent", "delivered", "skipped"):
        return notification
    if not settings.COMMERCE_ENABLED:
        notification.status = "skipped"
        notification.last_error = "Customer notifications are switched off (COMMERCE_ENABLED=false)"
        notification.save()
        return notification
    template = NotificationTemplate.objects.filter(code=notification.template_code, channel=notification.channel, is_active=True).first()
    notification.attempts += 1
    if template is None:
        notification.status = "skipped"
        notification.last_error = "No active template for this channel"
        notification.save()
        return notification
    context = order_context(notification.order, notification.template_code) if notification.order_id else {}
    try:
        if notification.channel == "email":
            provider = get_email_provider()
            result = provider.send(
                notification.recipient,
                render_plain(template.subject, context).strip(),
                render_plain(template.body_text, context),
                render(template.body_html, context) if template.body_html else "",
            )
        else:
            provider = get_whatsapp_provider()
            params = [str(context.get(key, "")) for key in template.whatsapp_params]
            if settings.WHATSAPP_MESSAGE_MODE == "text":
                from .whatsapp_templates import body_text, fill

                wording = body_text(template.whatsapp_template_name)
                if not wording:
                    raise DeliveryError(f"No wording for WhatsApp template '{template.whatsapp_template_name}'", retryable=False)
                result = provider.send_text(notification.recipient, fill(wording, params))
            else:
                result = provider.send_template(notification.recipient, template.whatsapp_template_name, template.whatsapp_language, params)
        notification.status = "sent"
        notification.provider = result.provider
        notification.provider_message_id = result.message_id[:120]
        notification.sent_at = timezone.now()
        notification.last_error = ""
        notification.next_retry_at = None
    except DeliveryError as exc:
        notification.last_error = str(exc)[:500]
        notification.status = "failed"
        if exc.retryable and notification.attempts < settings.NOTIFICATION_MAX_ATTEMPTS:
            notification.next_retry_at = timezone.now() + timedelta(minutes=2 ** notification.attempts)
        else:
            notification.next_retry_at = None
        logger.warning("Notification %s (%s) failed: %s", notification.pk, notification.channel, exc)
    except Exception as exc:  # noqa: BLE001 - template errors etc. must not break the order flow
        notification.status = "failed"
        notification.last_error = f"{exc.__class__.__name__}: {exc}"[:500]
        notification.next_retry_at = None
        logger.exception("Notification %s crashed", notification.pk)
    notification.save()
    return notification
