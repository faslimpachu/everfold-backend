"""Login code (OTP) delivery adapters: SMS or WhatsApp. Select with OTP_PROVIDER."""
from __future__ import annotations

import logging

import requests
from django.conf import settings

from common.security import mask_phone

logger = logging.getLogger(__name__)


class SMSDeliveryError(Exception):
    pass


class SMSProvider:
    name = "base"

    def is_configured(self) -> bool:
        return True

    def send_otp(self, phone: str, code: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleSMSProvider(SMSProvider):
    """Development only: records that an OTP was issued without revealing the code."""

    name = "console"

    def send_otp(self, phone: str, code: str) -> None:
        logger.info("OTP issued to %s via console provider (code not logged)", mask_phone(phone))


class MSG91Provider(SMSProvider):
    """MSG91 OTP API (DLT-registered template required in India)."""

    name = "msg91"
    url = "https://control.msg91.com/api/v5/otp"

    def is_configured(self) -> bool:
        return bool(settings.MSG91_AUTH_KEY and settings.MSG91_OTP_TEMPLATE_ID)

    def send_otp(self, phone: str, code: str) -> None:
        if not self.is_configured():
            raise SMSDeliveryError("MSG91 is not configured")
        try:
            resp = requests.post(
                self.url,
                params={"template_id": settings.MSG91_OTP_TEMPLATE_ID, "mobile": phone.lstrip("+"), "otp": code},
                headers={"authkey": settings.MSG91_AUTH_KEY, "Content-Type": "application/json"},
                timeout=10,
            )
            data = resp.json() if resp.content else {}
        except (requests.RequestException, ValueError) as exc:
            raise SMSDeliveryError("SMS provider unreachable") from exc
        if resp.status_code >= 400 or data.get("type") == "error":
            raise SMSDeliveryError(f"SMS provider rejected request ({resp.status_code})")


class WhatsAppOTPProvider(SMSProvider):
    """Login codes over WhatsApp, using an approved Authentication template (body {{1}} = code, optional Copy code button)."""

    name = "whatsapp"

    def is_configured(self) -> bool:
        from apps.notifications.providers import get_whatsapp_provider

        if settings.WHATSAPP_MESSAGE_MODE == "text":
            return get_whatsapp_provider().is_configured()
        return bool(settings.WHATSAPP_OTP_TEMPLATE) and get_whatsapp_provider().is_configured()

    def send_otp(self, phone: str, code: str) -> None:
        from apps.notifications.providers import DeliveryError, get_whatsapp_provider

        if settings.WHATSAPP_MESSAGE_MODE == "text":
            minutes = max(1, settings.OTP_TTL_SECONDS // 60)
            try:
                get_whatsapp_provider().send_text(phone, f"{code} is your Everfold login code. It expires in {minutes} minutes. Do not share it with anyone.")
            except DeliveryError as exc:
                raise SMSDeliveryError(str(exc)) from exc
            return
        if not settings.WHATSAPP_OTP_TEMPLATE:
            raise SMSDeliveryError("WHATSAPP_OTP_TEMPLATE is not set")
        try:
            get_whatsapp_provider().send_template(
                phone,
                settings.WHATSAPP_OTP_TEMPLATE,
                settings.WHATSAPP_OTP_LANGUAGE,
                [code],
                [code] if settings.WHATSAPP_OTP_COPY_BUTTON else None,
            )
        except DeliveryError as exc:
            raise SMSDeliveryError(str(exc)) from exc


def get_sms_provider() -> SMSProvider:
    """The login-code channel, chosen by OTP_PROVIDER (falls back to SMS_PROVIDER)."""
    providers = {"console": ConsoleSMSProvider, "msg91": MSG91Provider, "whatsapp": WhatsAppOTPProvider}
    cls = providers.get(settings.OTP_PROVIDER)
    if cls is None:
        raise SMSDeliveryError(f"Unknown OTP provider {settings.OTP_PROVIDER}")
    if cls is ConsoleSMSProvider and settings.IS_PRODUCTION:
        raise SMSDeliveryError("Console SMS provider is not allowed in production")
    return cls()
