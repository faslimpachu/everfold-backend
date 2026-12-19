from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from common.exceptions import DomainError
from common.security import client_ip, hash_token, mask_phone, random_token

from .models import AuthSession, CustomerProfile, OTPChallenge, User
from .sms import SMSDeliveryError, get_sms_provider

logger = logging.getLogger(__name__)

PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not PHONE_RE.match(digits):
        raise DomainError("Enter a valid 10-digit Indian mobile number.", code="invalid_phone")
    return f"+91{digits}"


def _code_hash(phone: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"otp:{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def _rate_counter(key: str, window: int) -> int:
    added = cache.add(key, 1, window)
    if added:
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, window)
        return 1


def _require_phone_login() -> None:
    if "phone" not in settings.CUSTOMER_LOGIN_METHODS:
        raise DomainError("Mobile code sign-in is switched off. Please continue with Google.", code="login_method_unavailable", status_code=404)


def request_otp(phone_raw: str, ip: str) -> dict:
    _require_phone_login()
    phone = normalize_phone(phone_raw)
    now = timezone.now()
    ip_hash = hash_token(f"ip:{ip}") if ip else ""

    last = OTPChallenge.objects.filter(phone=phone, purpose="login").first()
    cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
    if last and (now - last.created_at).total_seconds() < cooldown:
        wait = int(cooldown - (now - last.created_at).total_seconds()) + 1
        raise DomainError(f"Please wait {wait}s before requesting another code.", code="otp_cooldown", status_code=429, extra={"retry_after": wait})

    if _rate_counter(f"otp:phone:{phone}", 3600) > settings.OTP_MAX_PER_PHONE_PER_HOUR:
        raise DomainError("Too many codes requested. Please try again later.", code="otp_rate_limited", status_code=429)
    if ip_hash and _rate_counter(f"otp:ip:{ip_hash}", 3600) > settings.OTP_MAX_PER_IP_PER_HOUR:
        raise DomainError("Too many requests from this network. Please try again later.", code="otp_rate_limited", status_code=429)

    # Fixed test code: everywhere in test mode, or (development only) for listed test numbers.
    use_test_code = settings.OTP_TEST_MODE or phone in {normalize_phone(n) for n in settings.OTP_TEST_NUMBERS}
    code = settings.OTP_TEST_CODE if use_test_code else "".join(secrets.choice("0123456789") for _ in range(settings.OTP_LENGTH))
    with transaction.atomic():
        # Invalidate older open challenges for this phone
        OTPChallenge.objects.filter(phone=phone, purpose="login", consumed_at__isnull=True).update(consumed_at=now)
        OTPChallenge.objects.create(
            phone=phone, code_hash=_code_hash(phone, code), expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS), ip_hash=ip_hash
        )
    if not use_test_code:
        try:
            get_sms_provider().send_otp(phone, code)
        except SMSDeliveryError as exc:
            logger.error("OTP delivery failed for %s: %s", mask_phone(phone), exc)
            raise DomainError("We couldn't send the code right now. Please try again.", code="otp_delivery_failed", status_code=503) from exc
    else:
        logger.info("OTP test mode: challenge created for %s", mask_phone(phone))
    return {"phone": phone, "expires_in": settings.OTP_TTL_SECONDS, "resend_in": cooldown, "test_mode": use_test_code,
            "channel": "whatsapp" if settings.OTP_PROVIDER == "whatsapp" else "sms"}


def verify_otp(phone_raw: str, code: str) -> User:
    _require_phone_login()
    phone = normalize_phone(phone_raw)
    code = (code or "").strip()
    if not re.fullmatch(r"\d{4,8}", code):
        raise DomainError("Enter the code we sent you.", code="otp_invalid")
    now = timezone.now()
    # Failure bookkeeping (attempt counters, lockout) must be committed BEFORE raising,
    # otherwise the rollback would silently reset the attempt limit.
    failure: DomainError | None = None
    user = None
    with transaction.atomic():
        challenge = (
            OTPChallenge.objects.select_for_update().filter(phone=phone, purpose="login", consumed_at__isnull=True)
            .order_by("-created_at").first()
        )
        if not challenge or challenge.expires_at <= now:
            failure = DomainError("This code has expired. Please request a new one.", code="otp_expired")
        elif challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            failure = DomainError("Too many incorrect attempts. Please request a new code.", code="otp_locked", status_code=429)
        else:
            challenge.attempts += 1
            if not hmac.compare_digest(challenge.code_hash, _code_hash(phone, code)):
                challenge.save(update_fields=["attempts"])
                remaining = settings.OTP_MAX_ATTEMPTS - challenge.attempts
                failure = DomainError("Incorrect code.", code="otp_incorrect", extra={"attempts_remaining": max(0, remaining)})
            else:
                challenge.consumed_at = now
                challenge.save(update_fields=["attempts", "consumed_at"])
                user, _ = User.objects.get_or_create(phone=phone)
                CustomerProfile.objects.get_or_create(user=user)
    if failure is not None:
        raise failure
    assert user is not None
    if not user.is_active:
        raise DomainError("This account is disabled. Please contact support.", code="account_disabled", status_code=403)
    return user


def create_session(user: User, request, *, staff: bool = False) -> str:
    raw = random_token(32)
    lifetime = timedelta(hours=settings.STAFF_SESSION_HOURS) if staff else timedelta(days=settings.AUTH_SESSION_DAYS)
    AuthSession.objects.create(
        user=user,
        key_hash=hash_token(raw),
        is_staff_session=staff,
        expires_at=timezone.now() + lifetime,
        user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:255],
        ip_hash=hash_token(f"ip:{client_ip(request)}"),
    )
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    return raw


def revoke_session(session: AuthSession) -> None:
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])


def revoke_all_sessions(user: User) -> int:
    return AuthSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())


def claim_guest_data(user: User, guest_key: str | None) -> None:
    """Attach the guest's designs, uploads and cart to the user after login."""
    if not guest_key:
        return
    from apps.cart.services import merge_guest_cart
    from apps.designs.services import claim_guest_designs

    claim_guest_designs(user, guest_key)
    merge_guest_cart(user, guest_key)


def set_auth_cookie(response, raw: str, *, staff: bool = False) -> None:
    response.set_cookie(
        settings.AUTH_COOKIE_NAME,
        raw,
        max_age=settings.STAFF_SESSION_HOURS * 3600 if staff else settings.AUTH_SESSION_DAYS * 86400,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="Lax",
        domain=settings.COOKIE_DOMAIN,
    )


def clear_auth_cookie(response) -> None:
    response.delete_cookie(settings.AUTH_COOKIE_NAME, domain=settings.COOKIE_DOMAIN, samesite="Lax")


# --- Staff login: password + authenticator code ---------------------------------------------
STAFF_LOGIN_MAX_FAILURES = 5
STAFF_LOGIN_LOCK_SECONDS = 15 * 60
_STAFF_LOGIN_ERROR = "Incorrect phone number, password or authenticator code."


def staff_login(phone_raw: str, password: str, code: str, ip: str) -> User:
    """Authenticate a staff member. One generic error for every failure; locks after repeated failures."""
    from common import totp

    try:
        phone = normalize_phone(phone_raw)
    except DomainError:
        raise DomainError(_STAFF_LOGIN_ERROR, code="staff_login_failed", status_code=400) from None
    keys = [f"staff-login-fail:phone:{hash_token(phone)}", f"staff-login-fail:ip:{hash_token(ip or '')}"]
    if any((cache.get(k) or 0) >= STAFF_LOGIN_MAX_FAILURES for k in keys):
        raise DomainError("Too many failed attempts. Try again in 15 minutes.", code="staff_login_locked", status_code=429)

    def fail() -> DomainError:
        for k in keys:
            _rate_counter(k, STAFF_LOGIN_LOCK_SECONDS)
        logger.warning("Staff login failed for %s", mask_phone(phone))
        return DomainError(_STAFF_LOGIN_ERROR, code="staff_login_failed", status_code=400)

    user = User.objects.filter(phone=phone, is_staff=True, is_active=True).first()
    if user:
        password_ok = user.check_password(password or "")
    else:
        # hash anyway, so response time does not reveal which numbers belong to staff
        from django.contrib.auth.hashers import make_password

        make_password(password or "")
        password_ok = False
    if not user or not password_ok or not user.totp_enabled_at:
        raise fail()
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        step = totp.match_step(user.totp_secret, code)
        if step is None or step <= user.totp_last_step:
            raise fail()
        user.totp_last_step = step
        user.save(update_fields=["totp_last_step"])
    for k in keys:
        cache.delete(k)
    return user


# --- Staff login: WhatsApp code (+ authenticator code when the account has one) -------------------
_STAFF_CODE_SENT = "If this number belongs to a staff account, we've sent it a 6-digit code."
_STAFF_OTP_ERROR = "That code isn't right, or it has expired."


def _staff_lock_keys(phone: str, ip: str) -> list[str]:
    return [f"staff-login-fail:phone:{hash_token(phone)}", f"staff-login-fail:ip:{hash_token(ip or '')}"]


def _staff_locked(keys: list[str]) -> None:
    if any((cache.get(k) or 0) >= STAFF_LOGIN_MAX_FAILURES for k in keys):
        raise DomainError("Too many failed attempts. Try again in 15 minutes.", code="staff_login_locked", status_code=429)


def request_staff_otp(phone_raw: str, ip: str) -> dict:
    """Send a staff sign-in code on WhatsApp. The answer is the same whether or not the number is a staff account,
    so the form can't be used to find out who works here; a code is only ever sent to an active staff number."""
    phone = normalize_phone(phone_raw)
    keys = _staff_lock_keys(phone, ip)
    _staff_locked(keys)
    now = timezone.now()
    cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
    last = OTPChallenge.objects.filter(phone=phone, purpose="staff").first()
    if last and (now - last.created_at).total_seconds() < cooldown:
        wait = int(cooldown - (now - last.created_at).total_seconds()) + 1
        raise DomainError(f"Please wait {wait}s before requesting another code.", code="otp_cooldown", status_code=429, extra={"retry_after": wait})
    ip_hash = hash_token(f"ip:{ip}") if ip else ""
    if _rate_counter(f"staff-otp:phone:{phone}", 3600) > settings.OTP_MAX_PER_PHONE_PER_HOUR:
        raise DomainError("Too many codes requested. Please try again later.", code="otp_rate_limited", status_code=429)
    if ip_hash and _rate_counter(f"staff-otp:ip:{ip_hash}", 3600) > settings.OTP_MAX_PER_IP_PER_HOUR:
        raise DomainError("Too many requests from this network. Please try again later.", code="otp_rate_limited", status_code=429)

    # Same rule as the shop sign-in: fixed test code in test mode, or for development test numbers (refused in production).
    use_test_code = settings.OTP_TEST_MODE or phone in {normalize_phone(n) for n in settings.OTP_TEST_NUMBERS}
    result = {"message": _STAFF_CODE_SENT, "expires_in": settings.OTP_TTL_SECONDS, "resend_in": cooldown,
              "test_mode": use_test_code, "channel": "whatsapp" if settings.OTP_PROVIDER == "whatsapp" else "sms"}
    user = User.objects.filter(phone=phone, is_staff=True, is_active=True).first()
    # A challenge row is written either way (keeps the cooldown and timing the same); only staff get a usable code.
    code = settings.OTP_TEST_CODE if use_test_code else "".join(secrets.choice("0123456789") for _ in range(settings.OTP_LENGTH))
    with transaction.atomic():
        OTPChallenge.objects.filter(phone=phone, purpose="staff", consumed_at__isnull=True).update(consumed_at=now)
        OTPChallenge.objects.create(
            phone=phone, purpose="staff", ip_hash=ip_hash, expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
            code_hash=_code_hash(f"staff:{phone}", code) if user else "", consumed_at=None if user else now,
        )
    if user is None:
        logger.warning("Staff code requested for a number that is not staff: %s", mask_phone(phone))
        return result
    if not use_test_code:
        try:
            get_sms_provider().send_otp(phone, code)
        except SMSDeliveryError as exc:
            logger.error("Staff OTP delivery failed for %s: %s", mask_phone(phone), exc)
            raise DomainError("We couldn't send the code right now. Please try again.", code="otp_delivery_failed", status_code=503) from exc
    return result


def verify_staff_otp(phone_raw: str, code: str, authenticator_code: str, ip: str) -> User:
    """Check the WhatsApp code and, if the account has an authenticator (or one is required), its code too."""
    from common import totp

    try:
        phone = normalize_phone(phone_raw)
    except DomainError:
        raise DomainError(_STAFF_OTP_ERROR, code="staff_login_failed") from None
    keys = _staff_lock_keys(phone, ip)
    _staff_locked(keys)
    code = (code or "").strip()
    authenticator_code = (authenticator_code or "").strip()
    now = timezone.now()

    def fail(message: str = _STAFF_OTP_ERROR, code_: str = "staff_login_failed") -> DomainError:
        for k in keys:
            _rate_counter(k, STAFF_LOGIN_LOCK_SECONDS)
        logger.warning("Staff sign-in failed for %s", mask_phone(phone))
        return DomainError(message, code=code_)

    failure: DomainError | None = None
    user: User | None = None
    with transaction.atomic():
        challenge = (OTPChallenge.objects.select_for_update().filter(phone=phone, purpose="staff", consumed_at__isnull=True)
                     .order_by("-created_at").first())
        if not challenge or challenge.expires_at <= now or not re.fullmatch(r"\d{6}", code):
            failure = fail()
        elif challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            failure = fail("Too many incorrect attempts. Request a new code.", "otp_locked")
        else:
            challenge.attempts += 1
            if not hmac.compare_digest(challenge.code_hash, _code_hash(f"staff:{phone}", code)):
                challenge.save(update_fields=["attempts"])
                failure = fail()
            else:
                user = User.objects.select_for_update().filter(phone=phone, is_staff=True, is_active=True).first()
                if user is None:
                    challenge.save(update_fields=["attempts"])
                    failure = fail()
                elif user.totp_enabled_at:
                    if not authenticator_code:
                        # right WhatsApp code: ask for the second code, keep the challenge open (attempts still count)
                        challenge.save(update_fields=["attempts"])
                        failure = DomainError("Enter the 6-digit code from your authenticator app.", code="authenticator_required")
                    else:
                        step = totp.match_step(user.totp_secret, authenticator_code)
                        if step is None or step <= user.totp_last_step:
                            challenge.save(update_fields=["attempts"])
                            failure = fail("That authenticator code isn't right.", "authenticator_incorrect")
                        else:
                            user.totp_last_step = step
                            user.save(update_fields=["totp_last_step"])
                elif settings.STAFF_REQUIRE_AUTHENTICATOR:
                    challenge.save(update_fields=["attempts"])
                    failure = DomainError("This staff account needs an authenticator app before it can sign in. Ask the owner to "
                                          "run create_admin --reset-2fa for it.", code="authenticator_setup_required", status_code=403)
                if failure is None:
                    challenge.consumed_at = now
                    challenge.save(update_fields=["attempts", "consumed_at"])
    if failure is not None:
        raise failure
    assert user is not None
    for k in keys:
        cache.delete(k)
    return user
