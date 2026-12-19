"""Customer sign-in with Google.

The browser gets a signed ID token from Google Identity Services and posts it here. The token is checked on the
server (Google's signature, our client ID, issuer, expiry) before anything in it is believed. No client secret is
involved: only the public client ID is needed.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import transaction
from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from common.exceptions import DomainError

from .models import CustomerProfile, User

logger = logging.getLogger(__name__)

# Accept a token from a moment ago when the server clock runs slightly behind Google's.
CLOCK_SKEW_SECONDS = 10


class _Request(google_requests.Request):
    """Google's signing keys are fetched with a short timeout, so a slow network can't tie up a worker."""

    def __call__(self, *args, **kwargs):
        kwargs["timeout"] = 10
        return super().__call__(*args, **kwargs)


def verify_credential(credential: str) -> dict:
    if not settings.GOOGLE_LOGIN_ENABLED:
        raise DomainError("Google sign-in isn't available right now.", code="login_method_unavailable", status_code=404)
    try:
        claims = id_token.verify_oauth2_token(credential, _Request(), settings.GOOGLE_CLIENT_ID, clock_skew_in_seconds=CLOCK_SKEW_SECONDS)
    except google_exceptions.TransportError as exc:
        logger.error("Could not fetch Google's signing keys: %s", type(exc).__name__)
        raise DomainError("We couldn't reach Google right now. Please try again.", code="google_unavailable", status_code=503) from exc
    except (ValueError, google_exceptions.GoogleAuthError) as exc:
        logger.warning("Google sign-in rejected: %s", type(exc).__name__)
        raise DomainError("Google sign-in didn't work. Please try again.", code="google_token_invalid") from exc
    if not claims.get("sub") or not claims.get("email") or claims.get("email_verified") is not True:
        raise DomainError("Your Google account needs a verified email address.", code="google_email_unverified")
    return claims


def user_from_claims(claims: dict) -> User:
    """Find or create the customer by Google's permanent account id, never by email: an email typed into an existing
    profile was not verified, so matching on it could hand one person's account to another."""
    email = claims["email"].strip().lower()[:254]
    name = str(claims.get("name") or "").strip()[:120]
    with transaction.atomic():
        user, created = User.objects.get_or_create(google_sub=claims["sub"], defaults={"email": email, "full_name": name})
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        elif not user.email:
            user.email = email
            user.save(update_fields=["email"])
        CustomerProfile.objects.get_or_create(user=user)
    if not user.is_active:
        raise DomainError("This account is disabled. Please contact support.", code="account_disabled", status_code=403)
    return user


def google_login(credential: str) -> User:
    return user_from_claims(verify_credential(credential))
