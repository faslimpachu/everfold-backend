"""Everfold's WhatsApp message templates: the single source of their wording.

Submitted to Meta by `manage.py whatsapp_templates`. In WHATSAPP_MESSAGE_MODE=text (testing only)
the same wording is sent as plain text, with {{1}}, {{2}} ... filled in.
"""
from __future__ import annotations

import re

LANG = "en"
EX = {"customer_name": "Asha", "order_number": "CAL7K2M9QX", "payment_id": "pay_Q1w2E3r4", "total": "₹509.00",
      "tracking_url": "https://everfolds.shop/track/CAL7K2M9QX", "courier": "Delhivery", "awb": "1490 2283 5521"}


# Body variables of each order template, in order: {template name: [context keys]}. Filled in by utility().
TEMPLATE_PARAMS: dict[str, list[str]] = {}


def utility(name: str, text: str, keys: list[str]) -> dict:
    TEMPLATE_PARAMS[name] = list(keys)
    return {"name": name, "language": LANG, "category": "UTILITY",
            "components": [{"type": "BODY", "text": text, "example": {"body_text": [[EX[k] for k in keys]]}}]}


TEMPLATES = [
    {"name": "login_code", "language": LANG, "category": "AUTHENTICATION",
     "components": [
         {"type": "BODY", "add_security_recommendation": True},
         {"type": "FOOTER", "code_expiration_minutes": 5},
         {"type": "BUTTONS", "buttons": [{"type": "OTP", "otp_type": "COPY_CODE", "text": "Copy code"}]},
     ]},
    utility("order_confirmation",
            "Hi {{1}}, thank you for your Everfold order {{2}}. Your payment {{3}} of {{4}} is confirmed. "
            "We will check your design and start printing within 1 to 2 working days. "
            "Follow your order here: {{5}} and we will message you at every step.",
            ["customer_name", "order_number", "payment_id", "total", "tracking_url"]),
    utility("payment_confirmation",
            "Hi {{1}}, for order {{2}} we have received payment {{3}} of {{4}}. "
            "We will keep you updated as your calendar moves through production.",
            ["customer_name", "order_number", "payment_id", "total"]),
    utility("production_started",
            "Hi {{1}}, good news: your calendar for order {{2}} is now being printed. "
            "Next comes a quality check and packing. Track it here: {{3}} anytime.",
            ["customer_name", "order_number", "tracking_url"]),
    utility("order_dispatched",
            "Hi {{1}}, your order {{2}} is on its way with {{3}}. Tracking number: {{4}}. "
            "Follow the delivery here: {{5}} and enjoy your calendar.",
            ["customer_name", "order_number", "courier", "awb", "tracking_url"]),
    utility("out_for_delivery",
            "Hi {{1}}, your order {{2}} is out for delivery today with {{3}}. Please keep your phone handy for the courier. "
            "Track it here: {{4}}",
            ["customer_name", "order_number", "courier", "tracking_url"]),
    utility("order_delivered",
            "Hi {{1}}, your order {{2}} has been delivered. We hope you love your calendar. Thank you for choosing Everfold.",
            ["customer_name", "order_number"]),
    utility("refund_update",
            "Hi {{1}}, we have updated the refund on order {{2}} for {{3}}. Banks usually take 5 to 7 working days to credit it.",
            ["customer_name", "order_number", "total"]),
    utility("order_cancelled",
            "Hi {{1}}, your Everfold order {{2}} has been cancelled. Your payment of {{3}} will be refunded to the original "
            "payment method, and we will message you here when the refund is issued.",
            ["customer_name", "order_number", "total"]),
]


def body_text(name: str) -> str:
    for tpl in TEMPLATES:
        if tpl["name"] == name:
            for comp in tpl["components"]:
                if comp["type"] == "BODY" and comp.get("text"):
                    return comp["text"]
    return ""


def fill(text: str, params: list[str]) -> str:
    """Replace {{1}}, {{2}} ... with the given values (missing values become '-')."""
    def sub(m: re.Match) -> str:
        i = int(m.group(1)) - 1
        value = str(params[i]).strip() if i < len(params) and params[i] is not None else ""
        return value or "-"
    return re.sub(r"\{\{(\d+)\}\}", sub, text)
