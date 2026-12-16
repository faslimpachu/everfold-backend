"""
Private object storage abstraction for customer photos, thumbnails and production files.

- local: files under PRIVATE_STORAGE_LOCAL_ROOT, served only through signed, expiring
  URLs handled by `common.views.signed_media` (development / single-host).
- s3: any S3-compatible private bucket; URLs are pre-signed GETs.

Nothing in private storage is ever publicly readable.
"""
from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.utils.functional import cached_property

SIGNING_SALT = "private-media"


def _signer() -> signing.TimestampSigner:
    return signing.TimestampSigner(salt=SIGNING_SALT, sep="~")


class StorageError(Exception):
    pass


@dataclass
class StoredObject:
    key: str
    size: int
    content_type: str


class PrivateStorage:
    def save(self, key: str, data: bytes, content_type: str) -> StoredObject:  # pragma: no cover - interface
        raise NotImplementedError

    def read(self, key: str) -> bytes:  # pragma: no cover
        raise NotImplementedError

    def exists(self, key: str) -> bool:  # pragma: no cover
        raise NotImplementedError

    def delete(self, key: str) -> None:  # pragma: no cover
        raise NotImplementedError

    def signed_url(self, key: str, ttl: int | None = None, download_name: str | None = None) -> str:  # pragma: no cover
        raise NotImplementedError


class LocalPrivateStorage(PrivateStorage):
    def __init__(self, root: Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root.resolve() not in path.parents:
            raise StorageError("Invalid storage key")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> StoredObject:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return StoredObject(key=key, size=len(data), content_type=content_type)

    def read(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError as exc:
            raise StorageError(f"Object not found: {key}") from exc

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()

    def signed_url(self, key: str, ttl: int | None = None, download_name: str | None = None) -> str:
        # "~" separates the parts instead of Django's ":": photo links with ":" in them came back 404 when
        # requested through the storefront's rewrite on Vercel (the same link straight to the API worked).
        token = _signer().sign_object({"k": key, "d": download_name}, compress=True)
        return f"/api/v1/media/{token}"

    @staticmethod
    def unsign(token: str, ttl: int | None = None) -> dict:
        max_age = ttl or settings.SIGNED_URL_TTL_SECONDS
        if "~" in token:
            return _signer().unsign_object(token, max_age=max_age)
        return signing.loads(token, salt=SIGNING_SALT, max_age=max_age)  # links issued before the change

    def local_path(self, key: str) -> Path:
        return self._path(key)


class S3PrivateStorage(PrivateStorage):
    @cached_property
    def client(self):
        import boto3
        from botocore.config import Config

        return boto3.client(
            "s3",
            # SigV4 is required by Cloudflare R2 and current AWS regions for pre-signed URLs.
            config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
            region_name=settings.S3_REGION,
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID or None,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY or None,
        )

    def save(self, key: str, data: bytes, content_type: str) -> StoredObject:
        extra = {"ServerSideEncryption": settings.S3_SERVER_SIDE_ENCRYPTION} if settings.S3_SERVER_SIDE_ENCRYPTION else {}
        self.client.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=data, ContentType=content_type, **extra)
        return StoredObject(key=key, size=len(data), content_type=content_type)

    def read(self, key: str) -> bytes:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return self.client.get_object(Bucket=settings.S3_BUCKET, Key=key)["Body"].read()
        except ClientError as exc:
            if _missing(exc):
                raise StorageError(f"Object not found: {key}") from exc
            raise StorageError(f"Storage error reading {key}: {_code(exc)}") from exc
        except BotoCoreError as exc:
            raise StorageError(f"Storage unreachable reading {key}") from exc

    def exists(self, key: str) -> bool:
        """True/False only for a definite answer; credential, permission or network problems raise StorageError."""
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            self.client.head_object(Bucket=settings.S3_BUCKET, Key=key)
            return True
        except ClientError as exc:
            if _missing(exc):
                return False
            raise StorageError(f"Storage error checking {key}: {_code(exc)}") from exc
        except BotoCoreError as exc:
            raise StorageError(f"Storage unreachable checking {key}") from exc

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=settings.S3_BUCKET, Key=key)

    def signed_url(self, key: str, ttl: int | None = None, download_name: str | None = None) -> str:
        params = {"Bucket": settings.S3_BUCKET, "Key": key}
        if download_name:
            params["ResponseContentDisposition"] = f'attachment; filename="{download_name}"'
        return self.client.generate_presigned_url("get_object", Params=params, ExpiresIn=ttl or settings.SIGNED_URL_TTL_SECONDS)


def _code(exc) -> str:
    return str(getattr(exc, "response", {}).get("Error", {}).get("Code", "unknown"))


def _missing(exc) -> bool:
    return _code(exc) in ("404", "NoSuchKey", "NotFound")


_storage: PrivateStorage | None = None


def private_storage() -> PrivateStorage:
    global _storage
    if _storage is None:
        if settings.PRIVATE_STORAGE_BACKEND == "s3":
            _storage = S3PrivateStorage()
        else:
            _storage = LocalPrivateStorage(settings.PRIVATE_STORAGE_LOCAL_ROOT)
    return _storage


def reset_private_storage() -> None:
    global _storage
    _storage = None


def guess_type(name: str) -> str:
    return mimetypes.guess_type(name)[0] or "application/octet-stream"
