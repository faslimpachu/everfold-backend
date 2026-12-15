from __future__ import annotations

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.db import connection
from django.http import Http404, HttpResponse
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from common.storage import LocalPrivateStorage, StorageError, guess_type, private_storage


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def health_live(request):
    return Response({"status": "ok"})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def health_ready(request):
    checks = {}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - health check reports, never raises
        checks["database"] = "error"
    try:
        cache.set("health:ping", "1", 5)
        checks["cache"] = "ok" if cache.get("health:ping") == "1" else "error"
    except Exception:  # noqa: BLE001 - health check reports, never raises
        checks["cache"] = "error"
    ok = all(v == "ok" for v in checks.values())
    return Response({"status": "ok" if ok else "degraded", "checks": checks, "environment": settings.ENVIRONMENT}, status=200 if ok else 503)


def signed_media(request, token: str):
    """Serve a private file from local storage after verifying a signed, expiring token."""
    storage = private_storage()
    if not isinstance(storage, LocalPrivateStorage):
        raise Http404
    try:
        payload = LocalPrivateStorage.unsign(token)
        data = storage.read(payload["k"])
    except (signing.BadSignature, signing.SignatureExpired, StorageError, KeyError):
        raise Http404 from None
    response = HttpResponse(data, content_type=guess_type(payload["k"]))
    response["Cache-Control"] = "private, max-age=600"
    response["X-Robots-Tag"] = "noindex"
    response["Content-Security-Policy"] = "default-src 'none'; img-src 'self'"
    if payload.get("d"):
        response["Content-Disposition"] = f'attachment; filename="{payload["d"]}"'
    return response
