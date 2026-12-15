"""Create (or update) a super admin who signs in with a password and an authenticator app.

    python manage.py create_admin --phone 98XXXXXXXX --name "Your Name"

Asks for the password (hidden, typed twice), then prints a setup key for Google Authenticator,
Microsoft Authenticator, 1Password or similar. Add --reset-2fa to issue a new key (for a lost phone).
Sign in at /staff/login.
"""
from __future__ import annotations

import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import normalize_phone, revoke_all_sessions
from common import totp


class Command(BaseCommand):
    help = "Create or update a super admin (password + authenticator app)."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True)
        parser.add_argument("--name", default="Store Admin")
        parser.add_argument("--reset-2fa", action="store_true", help="Issue a new authenticator key.")
        parser.add_argument("--keep-password", action="store_true", help="Do not ask for a new password.")

    def handle(self, *args, **opts):
        try:
            phone = normalize_phone(opts["phone"])
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"Invalid phone number: {exc}") from exc
        user, created = User.objects.get_or_create(phone=phone, defaults={"full_name": opts["name"]})
        if not (opts["keep_password"] and user.has_usable_password()):
            password = getpass.getpass("New admin password (12+ characters): ")
            if password != getpass.getpass("Repeat password: "):
                raise CommandError("Passwords do not match.")
            try:
                validate_password(password, user)
            except ValidationError as exc:
                raise CommandError(" ".join(exc.messages)) from exc
            user.set_password(password)
        user.is_staff, user.is_superuser, user.staff_role, user.is_active = True, True, "super_admin", True
        new_key = opts["reset_2fa"] or not user.totp_enabled_at
        if new_key:
            user.totp_secret = totp.new_secret()
            user.totp_enabled_at = timezone.now()
            user.totp_last_step = 0
        user.save()
        revoke_all_sessions(user)
        masked = f"{phone[:3]}*****{phone[-4:]}"
        self.stdout.write(self.style.SUCCESS(f"{'Created' if created else 'Updated'} super admin {masked}."))
        if new_key:
            self.stdout.write("\nAdd this key to your authenticator app (choose 'enter a setup key', time based):\n")
            self.stdout.write(f"  Account: Everfold Admin ({masked})\n  Key:     {user.totp_secret}\n")
            self.stdout.write(f"\nOr turn this link into a QR code on your own computer:\n  {totp.provisioning_uri(user.totp_secret, masked)}\n")
            self.stdout.write(self.style.WARNING("\nThe key is shown only now. Anyone with it plus your password can sign in.\n"))
        self.stdout.write("Sign in at /staff/login: your mobile number, the code we send on WhatsApp, then the authenticator code.")
