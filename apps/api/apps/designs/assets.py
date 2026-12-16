"""Customer photo ingestion: strict validation, private storage, derived editor copies."""
from __future__ import annotations

import hashlib
import io
import math
import uuid

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from common.exceptions import DomainError
from common.storage import private_storage

from .models import DesignAsset

import logging

logger = logging.getLogger(__name__)

# MPO is a JPEG with extra pictures attached (iPhone HDR camera shots carry a gain map that way); its first
# picture is an ordinary JPEG, which is what Pillow decodes and what the print renderer reads.
ALLOWED_FORMATS = {"JPEG": ("image/jpeg", "jpg"), "MPO": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}


def _encode_jpeg(img: Image.Image, max_px: int, quality: int) -> tuple[bytes, int, int]:
    copy = img.copy()
    copy.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
    if copy.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", copy.size, (255, 255, 255))
        rgba = copy.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[-1])
        copy = background
    elif copy.mode != "RGB":
        copy = copy.convert("RGB")
    buf = io.BytesIO()
    copy.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)  # no EXIF → strips GPS
    return buf.getvalue(), copy.width, copy.height


def ingest_upload(uploaded_file, *, user=None, guest_key: str | None = None, rights_confirmed: bool) -> DesignAsset:
    if not rights_confirmed:
        raise DomainError("Please confirm you have the rights to print this photo.", code="rights_not_confirmed")
    if uploaded_file.size > settings.UPLOAD_MAX_BYTES:
        raise DomainError(f"Photo is larger than {settings.UPLOAD_MAX_BYTES // (1024 * 1024)} MB.", code="file_too_large")
    data = uploaded_file.read()
    if len(data) > settings.UPLOAD_MAX_BYTES:
        raise DomainError("Photo is too large.", code="file_too_large")

    Image.MAX_IMAGE_PIXELS = settings.UPLOAD_MAX_PIXELS
    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format
        pixels = probe.size[0] * probe.size[1]
        # Decide from the header, before decoding anything: Pillow itself only refuses at 2x MAX_IMAGE_PIXELS
        # and would fully decode an image between 1x and 2x the limit (hundreds of MB of memory).
        if fmt not in ALLOWED_FORMATS:
            raise DomainError("Unsupported format. Use JPG, PNG or WebP.", code="invalid_image")
        if pixels > (settings.UPLOAD_MAX_PIXELS if fmt in ("JPEG", "MPO") else min(settings.UPLOAD_MAX_PIXELS, settings.UPLOAD_MAX_PIXELS_LOSSLESS)):
            raise DomainError(f"Photo has too many pixels (maximum {settings.UPLOAD_MAX_PIXELS // 1_000_000} megapixels).", code="image_too_large")
        probe.verify()
        img = Image.open(io.BytesIO(data))
        src_w, src_h = img.size
        orientation = img.getexif().get(0x0112, 1)
        # Only the editor copy and thumbnail are made here (the original is stored as uploaded), so never hold
        # the full-size bitmap: JPEGs are decoded directly at 1/2-1/8 scale, other formats shrink in place.
        # (thumbnail()'s own draft keeps 2x the target size: 48 MP still decoded at 12 MP, ~260 MB.)
        edge = settings.EDITOR_IMAGE_MAX_PX
        if fmt in ("JPEG", "MPO") and max(src_w, src_h) > edge:
            r = edge / max(src_w, src_h)
            img.draft(img.mode, (math.ceil(src_w * r), math.ceil(src_h * r)))
        img.thumbnail((settings.EDITOR_IMAGE_MAX_PX, settings.EDITOR_IMAGE_MAX_PX), Image.Resampling.LANCZOS)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise DomainError("This file isn't a supported photo. Use JPG, PNG or WebP.", code="invalid_image") from exc
    mime, ext = ALLOWED_FORMATS[fmt]

    oriented = ImageOps.exif_transpose(img)
    width, height = (src_h, src_w) if orientation in (5, 6, 7, 8) else (src_w, src_h)  # full-size, as displayed
    if min(width, height) < settings.UPLOAD_MIN_DIMENSION:
        raise DomainError(f"Photo is too small to print (minimum {settings.UPLOAD_MIN_DIMENSION}px).", code="image_too_small")

    editor_bytes, ew, eh = _encode_jpeg(oriented, settings.EDITOR_IMAGE_MAX_PX, 85)  # already this size
    thumb_bytes, _, _ = _encode_jpeg(oriented, settings.THUMB_IMAGE_MAX_PX, 78)

    asset_uuid = uuid.uuid4()
    owner = f"u{user.pk}" if user else f"g{(guest_key or '')[:16]}"
    prefix = f"assets/{owner}/{asset_uuid}"
    storage = private_storage()
    storage.save(f"{prefix}/original.{ext}", data, mime)
    storage.save(f"{prefix}/editor.jpg", editor_bytes, "image/jpeg")
    storage.save(f"{prefix}/thumb.jpg", thumb_bytes, "image/jpeg")

    return DesignAsset.objects.create(
        public_id=asset_uuid,
        user=user,
        guest_key=None if user else guest_key,
        original_key=f"{prefix}/original.{ext}",
        editor_key=f"{prefix}/editor.jpg",
        thumb_key=f"{prefix}/thumb.jpg",
        original_filename=(getattr(uploaded_file, "name", "") or "")[:255],
        mime_type=mime,
        size_bytes=len(data),
        width=width,
        height=height,
        editor_width=ew,
        editor_height=eh,
        checksum=hashlib.sha256(data).hexdigest(),
        rights_confirmed=True,
    )


def asset_payload(asset: DesignAsset) -> dict:
    storage = private_storage()
    return {
        "id": str(asset.public_id),
        "width": asset.width,
        "height": asset.height,
        "editorWidth": asset.editor_width,
        "editorHeight": asset.editor_height,
        "editorUrl": storage.signed_url(asset.editor_key),
        "thumbUrl": storage.signed_url(asset.thumb_key),
        "filename": asset.original_filename,
        "sizeBytes": asset.size_bytes,
        "createdAt": asset.created_at.isoformat(),
    }


def delete_asset_files(asset: DesignAsset) -> None:
    storage = private_storage()
    for key in (asset.original_key, asset.editor_key, asset.thumb_key):
        try:
            storage.delete(key)
        except Exception:  # noqa: BLE001 - best effort; record stays soft-deleted
            logger.warning("Could not delete stored object for asset %s", asset.pk, exc_info=True)
