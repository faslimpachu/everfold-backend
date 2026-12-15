import pytest

from apps.cms.models import ContactMessage

pytestmark = pytest.mark.django_db

PAYLOAD = {"topic": "bulk", "name": "Test Person", "email": "person@example.com", "phone": "", "order_number": "", "message": "We need 40 calendars for our team."}


def test_contact_message_is_stored_for_the_dashboard(client, django_user_model):
    r = client.post("/api/v1/contact/", PAYLOAD, format="json")
    assert r.status_code == 201
    msg = ContactMessage.objects.get()
    assert msg.topic == "bulk" and not msg.handled
    django_user_model.objects.create(phone="+919812300078", is_staff=True, is_superuser=True, staff_role="super_admin")
    client.login("9812300078")
    resp = client.get("/api/v1/admin/contact-messages/")
    data = resp.json()
    assert resp.status_code == 200, (resp.status_code, data)
    rows = data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list))
    assert rows[0]["email"] == "person@example.com" and rows[0]["topic"] == "bulk"


def test_spam_trap_is_ignored(client):
    r = client.post("/api/v1/contact/", {**PAYLOAD, "website": "http://spam.example"}, format="json")
    assert r.status_code == 201
    assert ContactMessage.objects.count() == 0


def test_validation(client):
    r = client.post("/api/v1/contact/", {**PAYLOAD, "email": "nope", "topic": "x"}, format="json")
    assert r.status_code == 400
