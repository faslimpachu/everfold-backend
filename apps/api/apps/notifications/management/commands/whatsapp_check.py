"""Check the WhatsApp (Meta Cloud API) setup by sending one template message.

    python manage.py whatsapp_check --to 9876543210                 # Meta's hello_world template
    python manage.py whatsapp_check --to 9876543210 --otp            # your login-code template
    python manage.py whatsapp_check --to 9876543210 --order CAL...   # an order confirmation

The access token is never printed. On Meta's test number, the recipient must first be
added under WhatsApp > API Setup > "To" (up to 5 numbers).
"""
from __future__ import annotations

import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.providers import DeliveryError, get_whatsapp_provider, whatsapp_number
from common.security import mask_phone


class Command(BaseCommand):
    help = "Send a test WhatsApp template message to check the Meta setup."

    def add_arguments(self, parser):
        parser.add_argument("--to", required=True, help="Recipient mobile number (10 digits or with country code)")
        parser.add_argument("--template", default="hello_world", help="Template name (default: hello_world)")
        parser.add_argument("--language", default="en_US", help="Template language code (hello_world is en_US)")
        parser.add_argument("--otp", action="store_true", help="Send the login-code template (WHATSAPP_OTP_TEMPLATE) with a random code")
        parser.add_argument("--order", help="Send this order's confirmation using the admin's WhatsApp template")

    def handle(self, *args, **opts):
        provider = get_whatsapp_provider()
        self.stdout.write(f"Provider: {provider.name}   Phone number ID set: {bool(settings.WHATSAPP_PHONE_NUMBER_ID)}   "
                          f"Token set: {bool(settings.WHATSAPP_ACCESS_TOKEN)}   API: {settings.WHATSAPP_API_VERSION}")
        if provider.name != "meta":
            raise CommandError("WHATSAPP_PROVIDER is not 'meta', so nothing would be sent. Set it in apps/api/.env.")
        if not provider.is_configured():
            raise CommandError("WHATSAPP_PHONE_NUMBER_ID and WHATSAPP_ACCESS_TOKEN must both be set in apps/api/.env.")
        to = opts["to"]
        self.stdout.write(f"Sending to {mask_phone('+' + whatsapp_number(to))}")
        try:
            if opts["otp"]:
                if not settings.WHATSAPP_OTP_TEMPLATE:
                    raise CommandError("Set WHATSAPP_OTP_TEMPLATE in apps/api/.env first.")
                code = "".join(secrets.choice("0123456789") for _ in range(settings.OTP_LENGTH))
                result = provider.send_template(to, settings.WHATSAPP_OTP_TEMPLATE, settings.WHATSAPP_OTP_LANGUAGE, [code],
                                                [code] if settings.WHATSAPP_OTP_COPY_BUTTON else None)
                self.stdout.write("Sent a random test code (not shown here: check the phone).")
            elif opts["order"]:
                from apps.notifications.models import NotificationTemplate
                from apps.notifications.services import order_context
                from apps.orders.models import Order

                order = Order.objects.filter(number=opts["order"]).first()
                if not order:
                    raise CommandError("No order with that number.")
                tpl = NotificationTemplate.objects.filter(code="order_confirmation", channel="whatsapp").first()
                if not tpl:
                    raise CommandError("No WhatsApp order_confirmation template in admin.")
                ctx = order_context(order, "order_confirmation")
                result = provider.send_template(to, tpl.whatsapp_template_name, tpl.whatsapp_language, [ctx.get(k, "") for k in tpl.whatsapp_params])
            else:
                result = provider.send_template(to, opts["template"], opts["language"], [])
        except DeliveryError as exc:
            raise CommandError(f"Not sent. {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Accepted by Meta. Message id: {result.message_id}"))
