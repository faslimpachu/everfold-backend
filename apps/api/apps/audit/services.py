from __future__ import annotations

from decimal import Decimal

from common.security import client_ip, hash_token

from .models import AuditLog

SENSITIVE_KEYS = {"password", "otp", "code", "secret", "token", "signature", "key_hash", "code_hash"}


def _clean(value):
    if isinstance(value, dict):
        return {k: ("[REDACTED]" if k.lower() in SENSITIVE_KEYS else _clean(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def audit(action: str, obj=None, *, request=None, actor=None, actor_type: str | None = None, summary: str = "", changes: dict | None = None,
          object_type: str | None = None, object_id: str | None = None) -> AuditLog:
    user = actor or (request.user if request is not None and getattr(request, "user", None) and request.user.is_authenticated else None)
    if actor_type is None:
        actor_type = "staff" if user is not None and user.is_staff else ("customer" if user is not None else "system")
    return AuditLog.objects.create(
        actor=user,
        actor_type=actor_type,
        action=action,
        object_type=object_type or (obj._meta.label if obj is not None else ""),
        object_id=object_id or (str(obj.pk) if obj is not None else ""),
        summary=summary[:255],
        changes=_clean(changes or {}),
        ip_hash=hash_token(f"ip:{client_ip(request)}") if request is not None else "",
    )
