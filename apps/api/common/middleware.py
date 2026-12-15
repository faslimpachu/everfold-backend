from __future__ import annotations

import secrets
import uuid

from django.conf import settings

from common.logging import set_request_id
from common.security import hash_token


class GuestIdentityMiddleware:
    """
    Guest-first shopping: every browser gets an opaque random guest token (HttpOnly
    cookie). Guest-owned carts, designs and uploads are keyed by the token's hash, so the
    raw token never touches the database.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw = request.COOKIES.get(settings.GUEST_COOKIE_NAME)
        if raw and (len(raw) < 32 or len(raw) > 128):
            raw = None
        request._guest_raw = raw
        request._guest_new = False
        request.guest_key = hash_token(raw) if raw else None

        def ensure_guest_key() -> str:
            if request.guest_key is None:
                request._guest_raw = secrets.token_urlsafe(32)
                request._guest_new = True
                request.guest_key = hash_token(request._guest_raw)
            return request.guest_key

        request.ensure_guest_key = ensure_guest_key
        # Issue the guest identity on the first API call (e.g. GET /cart/ on page load) so
        # later parallel writes (multi-photo upload) all share ONE guest key.
        if request.guest_key is None and request.path.startswith("/api/v1/") and not request.path.startswith(("/api/v1/payments/webhooks/", "/api/v1/health/")):
            ensure_guest_key()
        response = self.get_response(request)
        if request._guest_new:
            response.set_cookie(
                settings.GUEST_COOKIE_NAME,
                request._guest_raw,
                max_age=settings.GUEST_COOKIE_DAYS * 86400,
                httponly=True,
                secure=settings.COOKIE_SECURE,
                samesite="Lax",
                domain=settings.COOKIE_DOMAIN,
            )
        return response


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        set_request_id(rid[:64])
        response = self.get_response(request)
        response["X-Request-ID"] = rid[:64]
        set_request_id(None)
        return response


# Endpoints that belong to postponed commerce features (ordering, payments, customer login codes).
# Admin, catalogue, template, design, asset, studio, contact and staff-login APIs are never listed here.
COMMERCE_PATH_PREFIXES = (
    "/api/v1/cart/",
    "/api/v1/checkout/",
    "/api/v1/orders/",
    "/api/v1/payments/",
    "/api/v1/track/",
    "/api/v1/auth/otp/",
)


class CommerceGateMiddleware:
    """When COMMERCE_ENABLED is off, postponed commerce endpoints answer 404 'not available yet'.

    The code behind them is kept intact; switching the setting on restores them.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings
        from django.http import JsonResponse

        if not settings.COMMERCE_ENABLED and request.path.startswith(COMMERCE_PATH_PREFIXES):
            return JsonResponse(
                {"error": {"code": "not_available", "message": "Ordering opens soon. You can design and save your calendar now."}},
                status=404,
            )
        return self.get_response(request)
