"""Policies: drafts never leak to customers, publishing versions them, and orders record what was accepted."""
import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.cms.models import CMSPage
from apps.orders.models import Order
from apps.orders.tests.test_checkout_flow import place_order

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_client(client):
    User.objects.create(phone="+919812300091", is_staff=True, staff_role="content_manager")
    client.login("9812300091")
    return client


def test_drafts_are_loaded_without_touching_live_text(client):
    CMSPage.objects.filter(slug="terms").update(body="## Live terms", draft_body="")
    call_command("load_policy_drafts", verbosity=0)
    terms = CMSPage.objects.get(slug="terms")
    assert terms.body == "## Live terms" and terms.is_policy and "Who we are" in terms.draft_body
    assert client.get("/api/v1/cms/pages/terms/").json()["body"] == "## Live terms"
    # seller details not yet in Site settings are listed for the reviewer
    assert "Grievance Officer name" in terms.review_notes


def test_new_policy_pages_start_unpublished(client):
    CMSPage.objects.filter(slug="grievance-redressal").delete()
    call_command("load_policy_drafts", verbosity=0)
    assert CMSPage.objects.get(slug="grievance-redressal").is_published is False
    assert client.get("/api/v1/cms/pages/grievance-redressal/").status_code == 404
    assert "grievance-redressal" not in [p["slug"] for p in client.get("/api/v1/cms/pages/").json()]


def test_publishing_a_draft_bumps_the_version(staff_client):
    page = CMSPage.objects.get(slug="terms")
    page.is_policy = True
    page.draft_body = "## New terms"
    page.save()
    before = page.version
    r = staff_client.post(f"/api/v1/admin/pages/{page.pk}/publish-draft/", {"effective_date": "2027-01-01"})
    assert r.status_code == 200, r.content
    page.refresh_from_db()
    assert (page.body, page.draft_body, page.version, str(page.effective_date)) == ("## New terms", "", before + 1, "2027-01-01")
    assert staff_client.post(f"/api/v1/admin/pages/{page.pk}/publish-draft/", {}).status_code == 400  # nothing left to publish
    public = staff_client.get("/api/v1/cms/pages/terms/").json()
    assert public["version"] == before + 1 and public["effective_date"] == "2027-01-01"


def test_customers_cannot_publish(client):
    client.login("9876543299")
    page = CMSPage.objects.get(slug="terms")
    assert client.post(f"/api/v1/admin/pages/{page.pk}/publish-draft/", {}).status_code in (401, 403)


def test_order_records_the_policy_versions_accepted(client, make_design, django_capture_on_commit_callbacks):
    CMSPage.objects.filter(slug__in=["terms", "privacy-policy", "refund-policy"]).update(is_policy=True, is_published=True)
    CMSPage.objects.filter(slug="terms").update(version=3)
    CMSPage.objects.filter(slug="privacy-policy").update(version=1)
    result, _ = place_order(client, make_design, django_capture_on_commit_callbacks)
    versions = Order.objects.get(number=result["order_number"]).policy_versions
    assert versions["terms"] == 3 and versions["privacy-policy"] == 1 and "refund-policy" in versions
