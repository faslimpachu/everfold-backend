"""Every mobile number the site stores is an Indian mobile, saved as +91XXXXXXXXXX."""

import pytest

from apps.cms.models import ContactMessage, SiteSettings

pytestmark = pytest.mark.django_db

CONTACT = {"topic": "bulk", "name": "Test Person", "email": "person@example.com", "order_number": "", "message": "Hello there, we need calendars."}


@pytest.mark.parametrize("raw", ["9876543210", "+91 98765 43210", "919876543210", "09876543210"])
def test_contact_phone_is_normalised(client, raw):
    r = client.post("/api/v1/contact/", {**CONTACT, "phone": raw}, format="json")
    assert r.status_code == 201, r.json()
    assert ContactMessage.objects.get().phone == "+919876543210"


@pytest.mark.parametrize("raw", ["12345", "5876543210", "98765432101", "+1 415 555 0100"])
def test_contact_phone_rejects_non_indian_mobiles(client, raw):
    r = client.post("/api/v1/contact/", {**CONTACT, "phone": raw}, format="json")
    assert r.status_code == 400
    assert "phone" in r.json()["error"]["fields"]


def test_contact_phone_is_optional(client):
    assert client.post("/api/v1/contact/", {**CONTACT, "phone": ""}, format="json").status_code == 201


def test_site_settings_phones(client, django_user_model):
    django_user_model.objects.create(phone="+919812300078", is_staff=True, is_superuser=True, staff_role="super_admin")
    client.login("9812300078")
    r = client.put("/api/v1/admin/site-settings/", {"support_phone": "98123 45678", "whatsapp_number": "+919812345679"}, format="json")
    assert r.status_code == 200, r.json()
    s = SiteSettings.load()
    assert (s.support_phone, s.whatsapp_number) == ("+919812345678", "+919812345679")
    assert client.put("/api/v1/admin/site-settings/", {"whatsapp_number": "123"}, format="json").status_code == 400
    assert client.put("/api/v1/admin/site-settings/", {"support_phone": ""}, format="json").status_code == 200
    assert SiteSettings.load().support_phone == ""
