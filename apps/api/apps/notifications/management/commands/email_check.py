"""Check the email setup by sending one real message from DEFAULT_FROM_EMAIL (care@everfolds.shop).

    python manage.py email_check --to you@example.com                 # a short test message
    python manage.py email_check --to you@example.com --order CAL...  # that order's confirmation email, as customers get it

Passwords and API keys are never printed.
"""
from __future__ import annotations

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.notifications.models import NotificationTemplate
from apps.notifications.providers import DeliveryError, get_email_provider
from apps.notifications.services import order_context, render, render_plain
from common.security import mask_email


class Command(BaseCommand):
    help = "Send a test email to check the email provider and sender address."

    def add_arguments(self, parser):
        parser.add_argument("--to", required=True, help="Recipient email address")
        parser.add_argument("--order", help="Send this order's confirmation email (uses the order_confirmation email template)")
        parser.add_argument("--template", default="order_confirmation", help="Template code used with --order")

    def handle(self, *args, **opts):
        provider = get_email_provider()
        self.stdout.write(f"Provider: {provider.name}   From: {settings.DEFAULT_FROM_EMAIL}   Reply-To: {settings.EMAIL_REPLY_TO or '-'}")
        if provider.name == "smtp":
            security = "SSL" if settings.EMAIL_USE_SSL else "STARTTLS" if settings.EMAIL_USE_TLS else "none"
            self.stdout.write(f"SMTP host: {settings.EMAIL_HOST or '(not set)'}:{settings.EMAIL_PORT}  security: {security}  "
                              f"user set: {bool(settings.EMAIL_HOST_USER)}  password set: {bool(settings.EMAIL_HOST_PASSWORD)}")
        elif provider.name == "resend":
            self.stdout.write(f"Resend API key set: {bool(settings.RESEND_API_KEY)}")
        else:
            raise CommandError("EMAIL_PROVIDER is 'console', so nothing would be sent. Set EMAIL_PROVIDER=smtp (or resend) in apps/api/.env.")
        if not provider.is_configured():
            raise CommandError("The email provider is not fully configured. See the settings listed above.")

        to = opts["to"].strip()
        if opts["order"]:
            from apps.orders.models import Order

            order = Order.objects.filter(number=opts["order"]).first()
            if order is None:
                raise CommandError(f"Order {opts['order']} not found.")
            template = NotificationTemplate.objects.filter(code=opts["template"], channel="email", is_active=True).first()
            if template is None:
                raise CommandError(f"No active email template '{opts['template']}'. Add it in the admin (Settings > Notification templates) or import the store data.")
            context = order_context(order, opts["template"])
            subject = render_plain(template.subject, context).strip()
            text = render_plain(template.body_text, context)
            html = render(template.body_html, context) if template.body_html else ""
        else:
            subject = "Everfold email check"
            text = (f"This is a test message from {settings.DEFAULT_FROM_EMAIL}.\n\n"
                    "If you can read this, order confirmation emails will be delivered the same way.\n")
            html = ""

        self.stdout.write(f"Sending '{subject}' to {mask_email(to)}")
        try:
            result = provider.send(to, subject, text, html)
        except DeliveryError as exc:
            raise CommandError(f"Not sent: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Sent via {result.provider}. Message id: {result.message_id or '-'}"))
        self.stdout.write("Check the inbox (and the spam folder). If it lands in spam, add the SPF and DKIM records your mail host gives you.")
