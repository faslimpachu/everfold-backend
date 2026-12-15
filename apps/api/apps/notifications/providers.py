"""Email and WhatsApp delivery adapters. Channels are fully independent."""
from __future__ import annotations

import logging
import re
import smtplib
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.mail.message import make_msgid

from common.security import mask_email, mask_phone

logger = logging.getLogger(__name__)


class DeliveryError(Exception):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


@dataclass
class DeliveryResult:
    provider: str
    message_id: str


class EmailProvider:
    name = "base"

    def is_configured(self) -> bool:
        return True

    def send(self, to: str, subject: str, text: str, html: str) -> DeliveryResult:  # pragma: no cover
        raise NotImplementedError


class ConsoleEmail(EmailProvider):
    """Development: records the send without contacting any server."""

    name = "console"

    def send(self, to, subject, text, html):
        logger.info("Email '%s' to %s handled by console provider", subject, mask_email(to))
        return DeliveryResult("console", "console")


class ResendEmail(EmailProvider):
    name = "resend"

    def is_configured(self) -> bool:
        return bool(settings.RESEND_API_KEY and settings.DEFAULT_FROM_EMAIL)

    def send(self, to, subject, text, html):
        if not self.is_configured():
            raise DeliveryError("Resend is not configured", retryable=False)
        try:
            resp = requests.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                json={"from": settings.DEFAULT_FROM_EMAIL, "to": [to], "subject": subject, "text": text, "html": html or None,
                      **({"reply_to": [settings.EMAIL_REPLY_TO]} if settings.EMAIL_REPLY_TO else {})},
                timeout=15,
            )
        except requests.RequestException as exc:
            raise DeliveryError("Email provider unreachable") from exc
        if resp.status_code >= 400:
            try:
                detail = str((resp.json() or {}).get("message", ""))[:200]
            except ValueError:
                detail = ""
            raise DeliveryError(f"Email provider error {resp.status_code}{': ' + detail if detail else ''}",
                                retryable=resp.status_code >= 500 or resp.status_code == 429)
        return DeliveryResult("resend", str(resp.json().get("id", "")))


class SMTPEmail(EmailProvider):
    name = "smtp"

    def is_configured(self) -> bool:
        # A login name without its password would send unauthenticated, which mail hosts refuse.
        return bool(settings.EMAIL_HOST) and (not settings.EMAIL_HOST_USER or bool(settings.EMAIL_HOST_PASSWORD))

    def send(self, to, subject, text, html):
        if not settings.EMAIL_HOST:
            raise DeliveryError("SMTP is not configured: set EMAIL_HOST", retryable=False)
        if settings.EMAIL_HOST_USER and not settings.EMAIL_HOST_PASSWORD:
            raise DeliveryError("SMTP password missing: set EMAIL_HOST_PASSWORD in apps/api/.env", retryable=False)
        try:
            conn = get_connection("django.core.mail.backends.smtp.EmailBackend", timeout=settings.EMAIL_TIMEOUT)
            reply_to = [settings.EMAIL_REPLY_TO] if settings.EMAIL_REPLY_TO else None
            domain = settings.DEFAULT_FROM_EMAIL.rsplit("@", 1)[-1].strip(" >") or None
            message_id = make_msgid(domain=domain)
            msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to], connection=conn, reply_to=reply_to,
                                         headers={"Message-ID": message_id})
            if html:
                msg.attach_alternative(html, "text/html")
            msg.send()
        except smtplib.SMTPAuthenticationError as exc:
            raise DeliveryError("SMTP login failed: check EMAIL_HOST_USER and EMAIL_HOST_PASSWORD", retryable=False) from exc
        except smtplib.SMTPSenderRefused as exc:
            raise DeliveryError("SMTP server refused the sender address: DEFAULT_FROM_EMAIL must be a mailbox this login may send as",
                                retryable=False) from exc
        except smtplib.SMTPRecipientsRefused as exc:
            raise DeliveryError("SMTP server refused the recipient address", retryable=False) from exc
        except Exception as exc:  # noqa: BLE001
            raise DeliveryError(f"SMTP send failed: {exc.__class__.__name__}") from exc
        return DeliveryResult("smtp", message_id)


def whatsapp_number(phone: str) -> str:
    """Digits only, with country code (Meta's format). A bare 10-digit number gets the default country code."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = f"{settings.WHATSAPP_DEFAULT_COUNTRY_CODE}{digits}"
    return digits


def _param(value) -> str:
    """Meta rejects empty parameters and ones with newlines, tabs or runs of spaces."""
    text = re.sub(r"\s+", " ", str(value if value is not None else "")).strip()
    return (text or "-")[:1000]


class WhatsAppProvider:
    name = "base"

    def is_configured(self) -> bool:
        return True

    def send_template(self, to: str, template_name: str, language: str, params: list[str], button_params: list[str] | None = None) -> DeliveryResult:  # pragma: no cover
        raise NotImplementedError

    def send_text(self, to: str, text: str) -> DeliveryResult:  # pragma: no cover
        raise NotImplementedError


class ConsoleWhatsApp(WhatsAppProvider):
    """Development: records the send without contacting Meta. Parameters (which may hold codes) are not logged."""

    name = "console"

    def send_template(self, to, template_name, language, params, button_params=None):
        logger.info("WhatsApp template '%s' to %s handled by console provider", template_name, mask_phone(to))
        return DeliveryResult("console", "console")

    def send_text(self, to, text):
        logger.info("WhatsApp text to %s handled by console provider", mask_phone(to))
        return DeliveryResult("console", "console")


class MetaWhatsApp(WhatsAppProvider):
    """WhatsApp Business Cloud API (Meta). Every message uses a template approved in WhatsApp Manager."""

    name = "meta"

    def is_configured(self) -> bool:
        return bool(settings.WHATSAPP_PHONE_NUMBER_ID and settings.WHATSAPP_ACCESS_TOKEN)

    def send_template(self, to, template_name, language, params, button_params=None):
        if not self.is_configured():
            raise DeliveryError("WhatsApp is not configured", retryable=False)
        if not template_name:
            raise DeliveryError("No approved WhatsApp template configured", retryable=False)
        number = whatsapp_number(to)
        if len(number) < 11:
            raise DeliveryError("Invalid WhatsApp number", retryable=False)
        components = []
        if params:
            components.append({"type": "body", "parameters": [{"type": "text", "text": _param(p)} for p in params]})
        for index, value in enumerate(button_params or []):
            components.append({"type": "button", "sub_type": "url", "index": str(index), "parameters": [{"type": "text", "text": _param(value)[:15]}]})
        template = {"name": template_name, "language": {"code": language or "en"}}
        if components:
            template["components"] = components
        return self._post({"messaging_product": "whatsapp", "recipient_type": "individual", "to": number, "type": "template", "template": template})

    def send_text(self, to, text):
        """Plain text. Meta only delivers it within 24 hours of the recipient messaging the business (testing use)."""
        if not self.is_configured():
            raise DeliveryError("WhatsApp is not configured", retryable=False)
        number = whatsapp_number(to)
        if len(number) < 11:
            raise DeliveryError("Invalid WhatsApp number", retryable=False)
        if not (text or "").strip():
            raise DeliveryError("Empty WhatsApp message", retryable=False)
        return self._post({"messaging_product": "whatsapp", "recipient_type": "individual", "to": number, "type": "text",
                           "text": {"body": text[:4096], "preview_url": True}})

    def _post(self, body: dict) -> DeliveryResult:
        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        try:
            resp = requests.post(url, json=body, headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"}, timeout=15)
        except requests.RequestException as exc:
            raise DeliveryError("WhatsApp provider unreachable") from exc
        try:
            data = resp.json()
        except ValueError:
            data = {}
        if resp.status_code >= 400:
            err = data.get("error") or {}
            detail = (err.get("error_data") or {}).get("details") or err.get("message") or ""
            code = err.get("code", "")
            # Meta's message never contains the token; keep it short for the admin log.
            if code == 131047:
                detail = "More than 24 hours since this number messaged the business. Send any message to the business number, or use approved templates."
            message = f"WhatsApp error {resp.status_code}{f' (#{code})' if code else ''}: {detail}".strip().rstrip(":")
            retryable = resp.status_code >= 500 or resp.status_code == 429 or code in (4, 80007, 130429, 131016)
            raise DeliveryError(message[:400], retryable=retryable)
        messages = data.get("messages") or [{}]
        return DeliveryResult("meta", str(messages[0].get("id", "")))


def get_email_provider() -> EmailProvider:
    cls = {"console": ConsoleEmail, "resend": ResendEmail, "smtp": SMTPEmail}.get(settings.EMAIL_PROVIDER, ConsoleEmail)
    return cls()


def get_whatsapp_provider() -> WhatsAppProvider:
    cls = {"console": ConsoleWhatsApp, "meta": MetaWhatsApp}.get(settings.WHATSAPP_PROVIDER, ConsoleWhatsApp)
    return cls()
