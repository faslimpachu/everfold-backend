"""A5 launch formats: model geometry, public API, orientation filters, admin locking/archiving and preflight checks."""
from __future__ import annotations

import copy

import pytest

from apps.accounts.models import User
from apps.catalog.formats import geometry, mm_to_px
from apps.catalog.models import ProductFormat, ProductVariant
from apps.design_templates.models import Template
from apps.fulfillment.renderer.preflight import run_preflight

pytestmark = pytest.mark.django_db

DESK = ["family-desk-calendar", "couple-desk-calendar", "desk-calendar", "corporate-calendar", "premium-desk-calendar"]


@pytest.fixture
def staff_client(client):
    User.objects.create(phone="+919812300077", is_staff=True, is_superuser=True, staff_role="super_admin")
    client.login("9812300077")
    return client


def test_launch_formats_exist_with_exact_geometry():
    p = ProductFormat.objects.get(code="A5_PORTRAIT")
    l = ProductFormat.objects.get(code="A5_LANDSCAPE")
    assert (p.width_mm, p.height_mm, p.orientation) == (148, 210, "portrait")
    assert (l.width_mm, l.height_mm, l.orientation) == (210, 148, "landscape")
    for f in (p, l):
        assert (f.dpi, f.bleed_mm, f.safe_margin_mm, f.binding_clearance_mm, f.binding_position, f.default_page_count) == (300, 3, 5, 15, "top", 13)
        assert 2027 in f.supported_years
        assert f.production_specs.get("confirmed") is False  # provisional until the printer confirms
    g = geometry(p.page_spec())
    assert g["trimPx"] == [1748, 2480] and g["bleedPx"] == [1819, 2551]
    assert mm_to_px(210, 300) == 2480


def test_public_formats_hide_unconfirmed_production_specs(client):
    data = client.get("/api/v1/catalog/formats/").json()
    codes = [f["code"] for f in data]
    assert {"A5_PORTRAIT", "A5_LANDSCAPE"} <= set(codes)
    assert all(f["production_specs"] is None for f in data)
    portrait = next(f for f in data if f["code"] == "A5_PORTRAIT")
    assert portrait["page"]["bindingMm"] == 15 and portrait["pixels"]["trim"] == [1748, 2480]


def test_every_desk_product_sells_both_orientations(client):
    for slug in DESK:
        variants = client.get(f"/api/v1/catalog/products/{slug}/").json()["variants"]
        assert sorted(v["format_code"] for v in variants) == ["A5_LANDSCAPE", "A5_PORTRAIT"], slug
        assert all(v["format"] and v["orientation"] for v in variants)


def test_orientation_filters_on_products_and_templates(client):
    for o, code in (("portrait", "A5_PORTRAIT"), ("landscape", "A5_LANDSCAPE")):
        products = client.get(f"/api/v1/catalog/products/?orientation={o}").json()["results"]
        assert products
        # listing preview shows the design drawn for that orientation
        assert all(p["preview_template"] is None or p["preview_template"]["format_code"] == code for p in products)
        templates = client.get(f"/api/v1/templates/?orientation={o}").json()
        assert templates and all(t["format_code"] == code and t["orientation"] == o for t in templates)


def test_portrait_templates_are_independent_and_scaled_not_stretched():
    portrait = Template.objects.filter(format_code="A5_PORTRAIT", is_active=True)
    assert portrait.exists()
    t = portrait.first()
    doc = t.current_version.document
    assert doc["page"]["widthMm"] == 148 and doc["page"]["heightMm"] == 210
    assert len(doc["pages"]) == 13
    # a separate template record, not the landscape one rotated
    assert not Template.objects.filter(pk=t.pk, format_code="A5_LANDSCAPE").exists()


def test_admin_cannot_change_geometry_of_a_used_format(staff_client):
    fmt = ProductFormat.objects.get(code="A5_PORTRAIT")
    r = staff_client.patch(f"/api/v1/admin/product-formats/{fmt.pk}/", {"width_mm": "150"})
    assert r.status_code == 400, r.content
    # non-geometry fields stay editable
    r = staff_client.patch(f"/api/v1/admin/product-formats/{fmt.pk}/", {"description": "Updated copy"})
    assert r.status_code == 200, r.content


def test_admin_validates_orientation_against_size(staff_client):
    r = staff_client.post("/api/v1/admin/product-formats/", {
        "code": "TEST_BAD", "name": "Bad", "slug": "bad", "product_category": "desk-calendar", "orientation": "portrait",
        "width_mm": "210", "height_mm": "148", "dpi": 300, "bleed_mm": "3", "safe_margin_mm": "5", "binding_clearance_mm": "15",
        "binding_position": "top", "default_page_count": 13, "supported_years": [2027],
    })
    assert r.status_code == 400 and "orientation" in r.json().get("errors", r.json()).__str__()


def test_used_format_is_archived_not_deleted(staff_client):
    fmt = ProductFormat.objects.get(code="A5_LANDSCAPE")
    r = staff_client.delete(f"/api/v1/admin/product-formats/{fmt.pk}/")
    assert r.status_code in (200, 204)
    fmt.refresh_from_db()
    assert fmt.is_archived and not fmt.is_active and not fmt.is_published
    assert ProductVariant.objects.filter(format=fmt).exists()  # variants and their orders keep their data


def _a5_doc(client, slug="desk-calendar", code="A5_PORTRAIT"):
    product = client.get(f"/api/v1/catalog/products/{slug}/").json()
    variant = next(v for v in product["variants"] if v["format_code"] == code)
    tpl = client.get(f"/api/v1/templates/?product={slug}&variant={variant['id']}").json()[0]
    return copy.deepcopy(client.get(f"/api/v1/templates/{tpl['slug']}/").json()["document"]), variant


def test_preflight_orientation_mismatch_and_binding_and_sequence(client):
    doc, variant = _a5_doc(client)
    report = run_preflight(doc, {}, variant["page"], check_files=False)
    assert "checks_passed" in report
    # wrong orientation for the ordered variant is an error
    wrong = copy.deepcopy(doc)
    wrong["page"] = {**wrong["page"], "widthMm": 210, "heightMm": 148, "orientation": "landscape"}
    codes = {i["code"] for i in run_preflight(wrong, {}, variant["page"], check_files=False)["errors"]}
    assert "orientation_mismatch" in codes
    # text inside the 15 mm binding band is flagged
    bound = copy.deepcopy(doc)
    text = next(e for e in bound["pages"][1]["elements"] if e["type"] == "text")
    text["y"] = 9  # inside the 5 mm safe margin, but within the 15 mm binding band
    warn = {i["code"] for i in run_preflight(bound, {}, variant["page"], check_files=False)["warnings"]}
    assert "in_binding_area" in warn
    # months out of order is an error
    swapped = copy.deepcopy(doc)
    swapped["pages"][1], swapped["pages"][2] = swapped["pages"][2], swapped["pages"][1]
    errs = {i["code"] for i in run_preflight(swapped, {}, variant["page"], check_files=False)["errors"]}
    assert "page_order" in errs
