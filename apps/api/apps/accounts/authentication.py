from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication

from common.security import hash_token

from .models import AuthSession

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}


class _CSRFCheck(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


def enforce_csrf(request) -> None:
    check = _CSRFCheck(lambda req: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF Failed: {reason}")


class CookieSessionAuthentication(BaseAuthentication):
    """
    Opaque session token in an HttpOnly cookie, looked up by keyed hash. CSRF is enforced
    for ALL unsafe requests (guests included, since guest ownership is cookie-based),
    except on views that set `skip_csrf = True` (signed webhooks).
    """

    def authenticate(self, request):
        view = (request.parser_context or {}).get("view")
        if request.method not in SAFE_METHODS and not getattr(view, "skip_csrf", False):
            enforce_csrf(request._request)

        raw = request.COOKIES.get(settings.AUTH_COOKIE_NAME)
        if not raw:
            return None
        session = AuthSession.objects.select_related("user").filter(key_hash=hash_token(raw)).first()
        if not session or not session.is_valid or not session.user.is_active:
            return None
        now = timezone.now()
        if now - session.last_seen_at > timedelta(minutes=10):
            AuthSession.objects.filter(pk=session.pk).update(last_seen_at=now)
        request._request.auth_session = session
        session.user.staff_session = session.is_staff_session  # read by common.permissions.user_permissions
        return session.user, session

    def authenticate_header(self, request):
        return "Session"
