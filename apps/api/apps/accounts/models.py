from __future__ import annotations

import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from common.models import SoftDeleteModel, TimeStampedModel
from common.permissions import STAFF_ROLES

phone_validator = RegexValidator(r"^\+91[6-9]\d{9}$", "Enter a valid Indian mobile number.")
pincode_validator = RegexValidator(r"^[1-9]\d{5}$", "Enter a valid 6-digit PIN code.")


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone: str, password: str | None = None, **extra):
        if not phone:
            raise ValueError("Phone is required")
        user = self.model(phone=phone, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone: str, password: str | None = None, **extra):
        extra.update(is_staff=True, is_superuser=True, staff_role="super_admin")
        return self.create_user(phone, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Customers and staff. Customers sign in with Google or (when switched on) a mobile code; staff always have a phone."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    # Empty for customers who signed in with Google: their delivery number is on the order and address.
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True, validators=[phone_validator])
    # Google's permanent account id ("sub"). Emails can change hands, this never does.
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True, editable=False)
    email = models.EmailField(blank=True)
    full_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    staff_role = models.CharField(max_length=32, choices=STAFF_ROLES, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)
    # Staff two-factor login (authenticator app). Customers never use these.
    totp_secret = models.CharField(max_length=64, blank=True)
    totp_enabled_at = models.DateTimeField(null=True, blank=True)
    totp_last_step = models.BigIntegerField(default=0)  # blocks reuse of a code that already logged in

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        indexes = [models.Index(fields=["email"]), models.Index(fields=["full_name"])]

    def __str__(self) -> str:
        return self.full_name or self.phone or self.email or str(self.public_id)


class CustomerProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    whatsapp_opt_in = models.BooleanField(default=False)
    whatsapp_opt_in_at = models.DateTimeField(null=True, blank=True)
    marketing_opt_in = models.BooleanField(default=False)
    photo_marketing_consent = models.BooleanField(default=False, help_text="Explicit permission to feature creations publicly")
    notes = models.TextField(blank=True, help_text="Internal support notes")

    def __str__(self) -> str:
        return f"Profile<{self.user_id}>"


class Address(TimeStampedModel, SoftDeleteModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, validators=[phone_validator])
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    landmark = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=6, validators=[pincode_validator])
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "-updated_at"]


class OTPChallenge(models.Model):
    phone = models.CharField(max_length=15, db_index=True)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True, db_index=True)
    # "login" = shop sign-in; "staff" = admin sign-in. A code only works for the purpose it was sent for.
    purpose = models.CharField(max_length=10, default="login", db_index=True)

    class Meta:
        ordering = ["-created_at"]


class AuthSession(models.Model):
    """Server-side session; the browser holds only an opaque random token (HttpOnly cookie)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="auth_sessions")
    key_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    # Only sessions from the staff sign-in carry admin permissions (a shop sign-in by a staff member does not).
    is_staff_session = models.BooleanField(default=False)

    @property
    def is_valid(self) -> bool:
        return self.revoked_at is None and self.expires_at > timezone.now()


class SupportInteraction(TimeStampedModel):
    CHANNELS = [("phone", "Phone"), ("whatsapp", "WhatsApp"), ("email", "Email"), ("other", "Other")]
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="support_interactions")
    channel = models.CharField(max_length=16, choices=CHANNELS, default="phone")
    summary = models.TextField()
    order_number = models.CharField(max_length=32, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["-created_at"]
