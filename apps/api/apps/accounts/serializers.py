from __future__ import annotations

from rest_framework import serializers

from common.permissions import user_permissions

from .models import Address, AuthSession, CustomerProfile, SupportInteraction, User, phone_validator
from .services import normalize_phone


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)


class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)
    code = serializers.CharField(max_length=8)


class GoogleLoginSerializer(serializers.Serializer):
    credential = serializers.CharField(max_length=4096, trim_whitespace=True)


class MeSerializer(serializers.ModelSerializer):
    whatsapp_opt_in = serializers.BooleanField(source="profile.whatsapp_opt_in", required=False)
    marketing_opt_in = serializers.BooleanField(source="profile.marketing_opt_in", required=False)
    whatsapp_opt_in_decided = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["public_id", "phone", "email", "full_name", "is_staff", "staff_role", "permissions", "whatsapp_opt_in", "whatsapp_opt_in_decided",
                  "marketing_opt_in", "date_joined"]
        read_only_fields = ["public_id", "phone", "is_staff", "staff_role", "permissions", "whatsapp_opt_in_decided", "date_joined"]

    def get_whatsapp_opt_in_decided(self, obj) -> bool:
        """True once the customer has chosen yes or no for WhatsApp updates (so checkout can respect a 'no')."""
        profile = getattr(obj, "profile", None)
        return bool(profile and profile.whatsapp_opt_in_at)

    def get_permissions(self, obj) -> list[str]:
        return sorted(user_permissions(obj))

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("profile", {})
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save()
        if profile_data:
            from django.utils import timezone

            profile, _ = CustomerProfile.objects.get_or_create(user=instance)
            if "whatsapp_opt_in" in profile_data and profile_data["whatsapp_opt_in"] != profile.whatsapp_opt_in:
                profile.whatsapp_opt_in = profile_data["whatsapp_opt_in"]
                profile.whatsapp_opt_in_at = timezone.now()  # time of the customer's latest choice (yes or no)
            if "marketing_opt_in" in profile_data:
                profile.marketing_opt_in = profile_data["marketing_opt_in"]
            profile.save()
        return instance


class AddressSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = Address
        fields = ["id", "full_name", "phone", "line1", "line2", "landmark", "city", "state", "pincode", "is_default"]

    def validate_phone(self, value: str) -> str:
        phone = normalize_phone(value)
        phone_validator(phone)
        return phone

    def validate_full_name(self, value: str) -> str:
        if len(value.strip()) < 2:
            raise serializers.ValidationError("Enter the recipient's name.")
        return value.strip()


class SessionSerializer(serializers.ModelSerializer):
    current = serializers.SerializerMethodField()

    class Meta:
        model = AuthSession
        fields = ["id", "created_at", "last_seen_at", "expires_at", "user_agent", "current"]

    def get_current(self, obj) -> bool:
        request = self.context.get("request")
        current = getattr(getattr(request, "_request", None), "auth_session", None)
        return bool(current and current.pk == obj.pk)


class SupportInteractionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = SupportInteraction
        fields = ["id", "channel", "summary", "order_number", "created_at", "created_by_name"]
