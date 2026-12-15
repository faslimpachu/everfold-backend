"""A template is only offered, created and sold as the products its category (or its own list) allows."""
import pytest

from apps.catalog.models import Product
from apps.design_templates.compat import compatible_products
from apps.design_templates.models import Template, TemplateCategory

pytestmark = pytest.mark.django_db


def _a5_template_in(category_slugs):
    t = Template.objects.filter(category__slug__in=category_slugs, format_code__startswith="A5", is_active=True, products__isnull=True).first()
    assert t, f"no A5 template in {category_slugs}"
    return t


def _make_a5_family_template():
    cat, _ = TemplateCategory.objects.get_or_create(slug="family-collection", defaults={"name": "Family"})
    cat.products.set([Product.objects.get(slug="family-desk-calendar")])
    src = Template.objects.filter(format_code="A5_LANDSCAPE", is_active=True, current_version__isnull=False).first()
    t = Template.objects.create(name="Golden Test", slug="golden-test-a5", category=cat, format_code="A5_LANDSCAPE", is_active=True,
                                current_version=src.current_version)
    return t


def test_template_page_offers_only_its_category_products(client):
    t = _make_a5_family_template()
    res = client.get(f"/api/v1/templates/{t.slug}/page/")
    assert res.status_code == 200, res.content
    products = res.json()["products"]
    assert [p["slug"] for p in products] == ["family-desk-calendar"]
    assert products[0]["width_mm"] and products[0]["page_count"]


def test_no_mapping_means_no_products():
    cat = TemplateCategory.objects.create(slug="unmapped-test", name="Unmapped")
    src = Template.objects.filter(format_code="A5_PORTRAIT").first()
    t = Template.objects.create(name="Lonely", slug="lonely-a5", category=cat, format_code="A5_PORTRAIT")
    assert src and not compatible_products(t).exists()


def test_template_own_list_overrides_category():
    t = _make_a5_family_template()
    t.products.set([Product.objects.get(slug="couple-desk-calendar")])
    assert [p.slug for p in compatible_products(t)] == ["couple-desk-calendar"]


def test_product_template_listing_uses_the_same_rule(client):
    fam = Product.objects.get(slug="family-desk-calendar")
    v = fam.variants.filter(is_active=True, format_code="A5_LANDSCAPE").first()
    listed = client.get(f"/api/v1/templates/?product={fam.slug}&variant={v.pk}").json()
    assert listed
    for row in listed:
        t = Template.objects.get(slug=row["slug"])
        assert compatible_products(t).filter(pk=fam.pk).exists(), row["slug"]


def test_design_cannot_be_created_as_an_incompatible_product(client):
    t = _make_a5_family_template()
    corp = Product.objects.get(slug="corporate-calendar")
    v = corp.variants.get(is_active=True, format_code="A5_LANDSCAPE")
    r = client.post("/api/v1/designs/", {"variant_id": v.pk, "template_slug": t.slug})
    assert r.status_code == 400, r.content
    assert r.json()["error"]["code"] == "incompatible_product"
    fam_v = Product.objects.get(slug="family-desk-calendar").variants.get(is_active=True, format_code="A5_LANDSCAPE")
    assert client.post("/api/v1/designs/", {"variant_id": fam_v.pk, "template_slug": t.slug}).status_code == 201


def test_admin_bulk_archive_and_restore(client, monkeypatch):
    from apps.accounts.models import User
    from apps.cms import revalidation

    calls = []
    # no real storefront call (and no delayed second call leaking into later tests)
    monkeypatch.setattr(revalidation, "request_storefront_revalidation", lambda tags=None: calls.append(tags))

    User.objects.create(phone="+919812300092", is_staff=True, staff_role="content_manager")
    client.login("9812300092")
    ids = list(Template.objects.filter(format_code="A3P", is_active=True).values_list("pk", flat=True)[:3])
    r = client.post("/api/v1/admin/templates/bulk/", {"action": "archive", "ids": ids})
    assert r.status_code == 200 and r.json()["updated"] == 3, r.content
    assert Template.objects.filter(pk__in=ids, is_archived=True, is_active=False).count() == 3
    listed = client.get("/api/v1/admin/templates/?status=archived&page_size=100").json()["results"]
    assert set(ids) <= {t["id"] for t in listed}
    assert client.post("/api/v1/admin/templates/bulk/", {"action": "restore", "ids": ids}).json()["updated"] == 3
    assert client.post("/api/v1/admin/templates/bulk/", {"action": "delete", "ids": ids}).status_code == 400
    assert len(calls) == 2  # the storefront is told after each bulk change
    row = client.get(f"/api/v1/admin/templates/{ids[0]}/").json()
    assert row["printed_as"] == []  # A3 wall format: no product sells it
