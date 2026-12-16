import pytest

from apps.designs.models import Design, DesignAsset

pytestmark = pytest.mark.django_db


def test_guest_can_create_design_from_template(client, make_design):
    design = make_design(with_photo=False)
    assert design["revision"] == 1
    assert len(design["document"]["pages"]) == 13
    assert design["document"]["product"]["variantId"] == design["variant"]["id"]
    assert design["document"]["template"]["slug"]
    assert "gid" in client.cookies


def test_guest_identity_is_issued_on_first_api_call(client):
    # Prevents parallel first uploads from each minting a different guest identity.
    client.get("/api/v1/cart/")
    assert "gid" in client.cookies
    first = client.cookies["gid"].value
    client.get("/api/v1/cart/")
    assert client.cookies["gid"].value == first


def test_upload_valid_photo_and_store_original(client, jpeg):
    r = client.post("/api/v1/assets/", {"file": jpeg(3000, 2000), "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["width"] == 3000 and body["editorWidth"] <= 1600
    asset = DesignAsset.objects.get(public_id=body["id"])
    assert asset.original_key.endswith("original.jpg")
    assert body["editorUrl"].startswith("/api/v1/media/")
    assert client.get(body["thumbUrl"]).status_code == 200
    # Only URL-safe characters in photo links, and the form with a "/" added (as Vercel forwards it) works too.
    assert ":" not in body["thumbUrl"] and ":" not in body["editorUrl"]
    assert client.get(body["thumbUrl"] + "/").status_code == 200


def test_upload_accepts_iphone_multi_picture_jpeg(client):
    """iPhone HDR camera shots are JPEGs with a gain map attached, which Pillow reports as MPO."""
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (2000, 1500), (90, 140, 200)).save(buf, "MPO", save_all=True, append_images=[Image.new("RGB", (500, 375), (0, 0, 0))])
    buf.seek(0)
    assert Image.open(io.BytesIO(buf.getvalue())).format == "MPO"
    buf.name = "IMG_0001.JPG"
    r = client.post("/api/v1/assets/", {"file": buf, "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["width"] == 2000
    assert DesignAsset.objects.get(public_id=body["id"]).original_key.endswith("original.jpg")
    assert client.get(body["editorUrl"]).status_code == 200


def test_photo_links_issued_before_the_separator_change_still_work(client, jpeg):
    from django.core import signing

    from common.storage import SIGNING_SALT

    body = client.post("/api/v1/assets/", {"file": jpeg(1600, 1200), "rights_confirmed": "true"}, multipart=True).json()
    key = DesignAsset.objects.get(public_id=body["id"]).thumb_key
    old = signing.dumps({"k": key, "d": None}, salt=SIGNING_SALT, compress=True)
    assert client.get(f"/api/v1/media/{old}").status_code == 200


def test_upload_rejects_non_images_and_requires_rights(client, image_bytes):
    import io

    fake = io.BytesIO(b"%PDF-1.4 not an image")
    fake.name = "photo.jpg"
    r = client.post("/api/v1/assets/", {"file": fake, "rights_confirmed": "true"}, multipart=True)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_image"
    r = client.post("/api/v1/assets/", {"file": image_bytes(), "rights_confirmed": "false"}, multipart=True)
    assert r.json()["error"]["code"] == "rights_not_confirmed"
    r = client.post("/api/v1/assets/", {"file": image_bytes("GIF"), "rights_confirmed": "true"}, multipart=True)
    assert r.json()["error"]["code"] == "invalid_image"
    r = client.post("/api/v1/assets/", {"file": image_bytes("PNG", (100, 80)), "rights_confirmed": "true"}, multipart=True)
    assert r.json()["error"]["code"] == "image_too_small"


def test_signed_media_url_is_required(client):
    assert client.get("/api/v1/media/not-a-valid-token").status_code == 404


def test_autosave_with_revision_conflict(client, make_design):
    design = make_design(with_photo=False)
    doc = design["document"]
    doc["meta"]["familyName"] = "The Menons"
    r1 = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert r1.status_code == 200 and r1.json()["revision"] == 2
    stale = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "revision_conflict"
    assert stale.json()["error"]["currentRevision"] == 2


def test_invalid_document_rejected(client, make_design):
    design = make_design(with_photo=False)
    doc = design["document"]
    doc["pages"][1]["elements"].append({"id": "x1", "type": "text", "x": 0, "y": 0, "width": 10, "height": 10, "rotation": 0, "opacity": 1,
                                        "locked": False, "name": "user:text", "text": "hi", "binding": None, "role": "custom",
                                        "fontFamily": "Comic Sans MS", "fontWeight": "normal", "fontSize": 12, "color": "#000000",
                                        "align": "left", "lineHeight": 1.2, "letterSpacing": 0, "uppercase": False})
    r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert r.status_code == 400
    assert any("not available" in d for d in r.json()["error"]["details"])
    doc["pages"][1]["elements"].pop()
    doc["pages"][1]["elements"][0]["x"] = "evil"
    r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert r.status_code == 400


def test_page_geometry_cannot_be_changed_by_client(client, make_design):
    design = make_design(with_photo=False)
    doc = design["document"]
    doc["page"]["widthMm"] = 500
    r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert r.status_code == 400 and r.json()["error"]["code"] == "format_mismatch"


def test_cannot_reference_someone_elses_photo(client, other_client, make_design, jpeg):
    up = other_client.post("/api/v1/assets/", {"file": jpeg(), "rights_confirmed": "true"}, multipart=True)
    foreign = up.json()["id"]
    design = make_design(with_photo=False)
    doc = design["document"]
    doc["pages"][0]["elements"][0]["assetId"] = foreign
    r = client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    assert r.status_code == 400 and r.json()["error"]["code"] == "asset_not_owned"


def test_designs_are_isolated_between_guests(client, other_client, make_design):
    design = make_design(with_photo=False)
    other_client.get("/api/v1/auth/csrf/")
    assert other_client.get(f"/api/v1/designs/{design['id']}/").status_code == 404
    assert other_client.delete(f"/api/v1/designs/{design['id']}/").status_code == 404


def test_guest_designs_move_to_account_on_login(client, make_design):
    design = make_design()
    client.login("9876511111")
    d = Design.objects.get(public_id=design["id"])
    assert d.user.phone == "+919876511111" and d.guest_key is None
    assert DesignAsset.objects.filter(user=d.user).count() == 1
    assert client.get(f"/api/v1/designs/{design['id']}/").status_code == 200


def test_versions_duplicate_and_restore(client, make_design):
    design = make_design(with_photo=False)
    r = client.post(f"/api/v1/designs/{design['id']}/versions/", {"label": "first"})
    assert r.status_code == 201
    doc = design["document"]
    doc["meta"]["title"] = "Changed"
    client.put(f"/api/v1/designs/{design['id']}/", {"document": doc, "base_revision": 1})
    restored = client.post(f"/api/v1/designs/{design['id']}/versions/{r.json()['version']}/restore/", {"base_revision": 2})
    assert restored.status_code == 200 and restored.json()["revision"] == 3
    dup = client.post(f"/api/v1/designs/{design['id']}/duplicate/")
    assert dup.status_code == 201 and dup.json()["id"] != design["id"]
