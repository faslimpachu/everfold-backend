"""Object storage against an in-process S3 emulator (moto): private bucket behaviour and public media sync."""
from urllib.parse import parse_qs, urlparse

import boto3
import pytest
from django.core.files.storage import storages
from django.core.management import call_command
from moto import mock_aws

from common.storage import S3PrivateStorage, StorageError, reset_private_storage

REGION = "us-east-1"


@pytest.fixture
def s3(settings, monkeypatch):
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(k, "testing")
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(Bucket="private-test")
        client.create_bucket(Bucket="public-test")
        settings.PRIVATE_STORAGE_BACKEND = "s3"
        settings.S3_BUCKET = "private-test"
        settings.S3_REGION = REGION
        settings.S3_ENDPOINT_URL = None
        settings.S3_ACCESS_KEY_ID = "testing"
        settings.S3_SECRET_ACCESS_KEY = "testing"
        settings.SIGNED_URL_TTL_SECONDS = 600
        reset_private_storage()
        yield client
    reset_private_storage()


def test_private_roundtrip_is_encrypted_and_not_public(s3):
    st = S3PrivateStorage()
    st.save("guest/abc/photo.jpg", b"jpeg-bytes", "image/jpeg")
    head = s3.head_object(Bucket="private-test", Key="guest/abc/photo.jpg")
    assert head["ServerSideEncryption"] == "AES256"
    assert st.read("guest/abc/photo.jpg") == b"jpeg-bytes"
    acl = s3.get_object_acl(Bucket="private-test", Key="guest/abc/photo.jpg")
    assert not [g for g in acl["Grants"] if g["Grantee"].get("URI", "").endswith("AllUsers")]


def test_encryption_header_can_be_switched_off_for_r2(s3, settings):
    settings.S3_SERVER_SIDE_ENCRYPTION = ""
    S3PrivateStorage().save("k.pdf", b"%PDF", "application/pdf")
    assert "ServerSideEncryption" not in s3.head_object(Bucket="private-test", Key="k.pdf")


def test_signed_url_expires(s3):
    st = S3PrivateStorage()
    st.save("print/job-1.pdf", b"%PDF", "application/pdf")
    url = st.signed_url("print/job-1.pdf", ttl=120, download_name="job-1.pdf")
    q = parse_qs(urlparse(url).query)
    assert q["X-Amz-Expires"] == ["120"]
    assert "X-Amz-Signature" in q
    assert "attachment" in q["response-content-disposition"][0]


def test_aws_links_use_the_regional_address(s3, settings):
    settings.S3_REGION = "ap-southeast-2"
    url = S3PrivateStorage().signed_url("print/a.pdf", download_name="a.pdf")
    assert urlparse(url).netloc == "private-test.s3.ap-southeast-2.amazonaws.com"
    settings.S3_ENDPOINT_URL = "https://account.r2.cloudflarestorage.com"
    assert urlparse(S3PrivateStorage().signed_url("print/a.pdf", download_name="a.pdf")).netloc.endswith("account.r2.cloudflarestorage.com")


def test_page_images_come_through_our_own_domain(s3, settings, client):
    settings.PRIVATE_STORAGE_BACKEND = "s3"
    reset_private_storage()
    try:
        st = S3PrivateStorage()
        st.save("guest/a/photo.jpg", b"jpeg-bytes", "image/jpeg")
        url = st.signed_url("guest/a/photo.jpg")
        assert url.startswith("/api/v1/media/")
        r = client.get(url)
        assert (r.status_code, r.content, r["Content-Type"]) == (200, b"jpeg-bytes", "image/jpeg")
        assert "private" in r["Cache-Control"]
        assert client.get(url[:-3] + "xyz").status_code == 404
        assert client.get(st.signed_url("guest/a/gone.jpg")).status_code == 404
    finally:
        reset_private_storage()


def test_missing_object_vs_storage_failure(s3, settings):
    st = S3PrivateStorage()
    assert st.exists("nope") is False
    with pytest.raises(StorageError, match="not found"):
        st.read("nope")
    settings.S3_BUCKET = "bucket-that-does-not-exist"
    with pytest.raises(StorageError):
        S3PrivateStorage().read("anything")  # NoSuchBucket is an error, not "missing file"


def _use_public_bucket(settings):
    settings.PUBLIC_STORAGE_BACKEND = "s3"
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {"bucket_name": "public-test", "region_name": REGION, "access_key": "testing", "secret_key": "testing",
                        "querystring_auth": False, "file_overwrite": False, "default_acl": None, "signature_version": "s3v4"},
        },
    }


def test_sync_public_media_keeps_names_and_is_idempotent(s3, settings, tmp_path):
    (tmp_path / "products").mkdir()
    (tmp_path / "products" / "a.webp").write_bytes(b"img-a")
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "b.png").write_bytes(b"img-b")
    (tmp_path / "e2e-test").mkdir()
    (tmp_path / "e2e-test" / "skip.png").write_bytes(b"x")
    _use_public_bucket(settings)
    call_command("sync_public_media", "--source", str(tmp_path))
    keys = sorted(o["Key"] for o in s3.list_objects_v2(Bucket="public-test")["Contents"])
    assert keys == ["products/a.webp", "templates/b.png"]
    assert s3.head_object(Bucket="public-test", Key="products/a.webp")["ContentType"] == "image/webp"
    call_command("sync_public_media", "--source", str(tmp_path))  # second run uploads nothing new
    assert len(s3.list_objects_v2(Bucket="public-test")["Contents"]) == 2
    assert storages["default"].url("products/a.webp").endswith("/products/a.webp")


def test_sync_refuses_when_public_storage_is_local(settings):
    from django.core.management.base import CommandError

    settings.PUBLIC_STORAGE_BACKEND = "local"
    with pytest.raises(CommandError):
        call_command("sync_public_media")


@pytest.mark.parametrize("svg", [
    b'<?xml version="1.0"?><!DOCTYPE svg [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><svg xmlns="http://www.w3.org/2000/svg"><text>&b;</text></svg>',
    b'<!DOCTYPE svg SYSTEM "file:///etc/passwd"><svg xmlns="http://www.w3.org/2000/svg"/>',
])
def test_svg_with_doctype_or_entities_is_refused(svg):
    from apps.designs import studio
    from common.exceptions import DomainError

    with pytest.raises(DomainError, match="DOCTYPE"):
        studio._prepare_svg(svg)


def test_plain_svg_still_parses():
    from apps.designs import studio

    studio._prepare_svg(b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10" fill="#f00"/></svg>')
