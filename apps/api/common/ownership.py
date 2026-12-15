"""Ownership helpers: resources belong to an authenticated user OR a guest token hash."""
from __future__ import annotations

from django.db.models import Q

from common.exceptions import DomainError


def owner_q(request, user_field: str = "user", guest_field: str = "guest_key") -> Q:
    if request.user and request.user.is_authenticated:
        return Q(**{user_field: request.user})
    if request.guest_key:
        return Q(**{f"{user_field}__isnull": True, guest_field: request.guest_key})
    return Q(pk__in=[])


def owner_kwargs(request) -> dict:
    if request.user and request.user.is_authenticated:
        return {"user": request.user, "guest_key": None}
    return {"user": None, "guest_key": request.ensure_guest_key()}


def require_owner_identity(request) -> None:
    if not (request.user and request.user.is_authenticated) and not request.guest_key:
        raise DomainError("Session not found. Please refresh the page.", code="no_session", status_code=403)
