from __future__ import annotations

import hashlib
import hmac
import secrets

from django.conf import settings


def hash_token(raw: str) -> str:
    """Keyed hash for bearer secrets (session ids, guest ids) stored in the database."""
    return hmac.new(settings.SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()


def random_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def mask_phone(phone: str) -> str:
    return f"{phone[:3]}******{phone[-2:]}" if len(phone) > 6 else "***"


def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    name, domain = email.split("@", 1)
    return f"{name[:1]}***@{domain}"


def client_ip(request) -> str:
    """The visitor's IP, without trusting anything the visitor can write.

    1. From the storefront edge (Vercel middleware): X-Edge-Client-IP, only with the shared EDGE_PROXY_SECRET.
    2. Behind TRUSTED_PROXY_HOPS reverse proxies: the entry that the outermost trusted proxy appended to
       X-Forwarded-For (counting from the right; entries further left are client-supplied).
    3. Otherwise the TCP peer address.
    """
    import hmac

    from django.conf import settings

    meta = getattr(request, "META", {})
    secret = settings.EDGE_PROXY_SECRET
    if secret:
        given = meta.get("HTTP_X_EDGE_PROXY_SECRET", "")
        edge_ip = meta.get("HTTP_X_EDGE_CLIENT_IP", "").strip()
        if given and edge_ip and hmac.compare_digest(given.encode(), secret.encode()):
            return edge_ip[:64]
    hops = settings.TRUSTED_PROXY_HOPS
    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    if hops > 0 and forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops][:64]
    return meta.get("REMOTE_ADDR", "")
