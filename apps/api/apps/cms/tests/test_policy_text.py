"""Published policies: real text (no draft notes), and seller details filled from Site settings."""
import re
from pathlib import Path

import pytest

from apps.cms.models import CMSPage, SiteSettings
from apps.cms.policy_text import policy_details_missing, render_policy

pytestmark = pytest.mark.django_db

POLICIES = ["terms", "privacy-policy", "shipping-policy", "refund-policy", "cookie-policy", "photo-guidelines", "grievance-redressal"]
TEXTS = Path(__file__).resolve().parents[1] / "policies"


@pytest.mark.parametrize("slug", POLICIES)
def test_policy_files_have_no_draft_notes_or_unknown_placeholders(slug):
    text = (TEXTS / f"{slug}.md").read_text(encoding="utf-8")
    assert "To confirm" not in text and "Draft" not in text and "Owner action" not in text
    known = {"brand", "legal_name", "business_address", "gstin", "city", "support_email", "grievance_email", "grievance_officer", "whatsapp", "support_phone"}
    assert set(re.findall(r"\{\{\s*([a-z_]+)\s*\}\}", text)) <= known


@pytest.mark.parametrize("slug", POLICIES)
def test_policies_are_published_without_placeholders(client, slug):
    r = client.get(f"/api/v1/cms/pages/{slug}/")
    assert r.status_code == 200
    body = r.json()["body"]
    assert "{{" not in body and "To confirm" not in body and not body.lstrip().startswith("**Draft")
    assert r.json()["is_policy"] is True


def _site(**kw):
    site = SiteSettings.load()
    for k, v in kw.items():
        setattr(site, k, v)
    site.save()
    return site


def test_details_fill_in_and_missing_lines_are_left_out():
    site = _site(legal_name="", grievance_officer_name="", gstin="", support_email="care@everfolds.shop", whatsapp_number="+919876543210", business_address="")
    text = "- Seller: {{legal_name}}\n- Email: {{support_email}}\n- WhatsApp: {{whatsapp}}\n- GSTIN: {{gstin}}\nPlain line"
    assert render_policy(text, site) == ("- Email: [care@everfolds.shop](mailto:care@everfolds.shop)\n"
                                         "- WhatsApp: [+91 98765 43210](https://wa.me/919876543210)\nPlain line")
    assert set(policy_details_missing(site)) == {"Legal business name", "Business address", "Grievance Officer name"}

    site = _site(legal_name="Everfold Prints LLP", grievance_officer_name="A. Kumar", business_address="12 MG Road\nKochi 682001")
    out = render_policy("{{legal_name}}, {{business_address}}\nOfficer: {{grievance_officer}} {{grievance_email}}", site)
    assert out == "Everfold Prints LLP, 12 MG Road, Kochi 682001\nOfficer: A. Kumar [care@everfolds.shop](mailto:care@everfolds.shop)"
    assert policy_details_missing(site) == []


def test_a_section_with_no_details_left_is_hidden():
    site = _site(legal_name="", business_address="", gstin="")
    out = render_policy("## Seller details\n- Legal name: {{legal_name}}\n- GSTIN: {{gstin}}\n\n## Further help\nCall 1915.", site)
    assert out == "## Further help\nCall 1915."


def test_served_page_uses_current_settings(client):
    _site(grievance_officer_name="A. Kumar")
    assert "Name: A. Kumar" in client.get("/api/v1/cms/pages/grievance-redressal/").json()["body"]
    _site(grievance_officer_name="")
    assert "Name:" not in client.get("/api/v1/cms/pages/grievance-redressal/").json()["body"].split("## Seller details")[0].split("## Grievance Officer")[1]


def test_admin_settings_list_missing_details(client, django_user_model):
    django_user_model.objects.create(phone="+919812300078", is_staff=True, is_superuser=True, staff_role="super_admin")
    client.login("9812300078")
    _site(legal_name="", grievance_officer_name="")
    data = client.get("/api/v1/admin/site-settings/").json()
    assert "Legal business name" in data["policy_details_missing"] and "legal_name" in data


def test_footer_links_the_extra_policies():
    links = [link["href"] for col in SiteSettings.load().footer_columns if col.get("title") == "Policies" for link in col["links"]]
    assert "/cookie-policy" in links and "/grievance-redressal" in links


def test_published_versions(client):
    assert CMSPage.objects.get(slug="cookie-policy").is_published
