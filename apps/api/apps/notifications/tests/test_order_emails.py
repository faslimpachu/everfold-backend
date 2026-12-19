"""Email is the customers' only update channel, so every order step needs a correct email."""
import html
import importlib

import pytest
from django.apps import apps as django_apps

from apps.notifications.models import TEMPLATE_CODES, NotificationTemplate
from apps.notifications.services import NEXT_STEPS, render, render_plain

pytestmark = pytest.mark.django_db
migration = importlib.import_module("apps.notifications.migrations.0004_missing_order_emails")


def test_every_step_has_an_email_that_says_what_happened():
    for code, _ in TEMPLATE_CODES:
        t = NotificationTemplate.objects.get(code=code, channel="email", is_active=True)
        context = {"customer_name": "Asha", "order_number": "CAL1", "payment_id": "pay_1", "brand_name": "Everfold", "next_steps": NEXT_STEPS[code]}
        assert "CAL1" in render_plain(t.subject, context)
        text = render_plain(t.body_text, context)
        assert text.count(NEXT_STEPS[code]) == 1
        assert NEXT_STEPS[code] in html.unescape(render(t.body_html, context))
        assert "received your payment" not in text


@pytest.mark.parametrize("close", migration.OLD_CLOSES)
def test_migration_adds_missing_emails_and_keeps_admin_wording(close):
    emails = NotificationTemplate.objects.filter(channel="email")
    emails.filter(code__in=migration.MISSING).delete()
    emails.filter(code="refund_update").update(body_text=f"Hi\n{migration.OLD_OPEN}\n{close}")
    emails.filter(code="order_delivered").update(body_text="My own words")
    for _ in range(2):  # safe to run again
        migration.forwards(django_apps, None)
    assert emails.filter(code__in=migration.MISSING).count() == 2
    assert emails.get(code="refund_update").body_text == "Hi\n{{ next_steps }}\n{{ brand_name }}"
    assert emails.get(code="order_delivered").body_text == "My own words"
