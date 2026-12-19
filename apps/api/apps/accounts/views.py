from __future__ import annotations

from django.middleware.csrf import get_token, rotate_token
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from common.permissions import IsCustomer
from common.security import client_ip

from . import google, services
from .models import Address, AuthSession
from .serializers import AddressSerializer, GoogleLoginSerializer, MeSerializer, OTPRequestSerializer, OTPVerifySerializer, SessionSerializer


class CsrfView(APIView):
    authentication_classes: list = []

    def get(self, request):
        # get_token() marks the CSRF cookie for (re)issue by CsrfViewMiddleware.
        return Response({"csrfToken": get_token(request._request)})


class OTPRequestView(APIView):
    throttle_scope = "otp"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = OTPRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        result = services.request_otp(s.validated_data["phone"], client_ip(request))
        return Response(result)


class OTPVerifyView(APIView):
    throttle_scope = "otp"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = OTPVerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = services.verify_otp(s.validated_data["phone"], s.validated_data["code"])
        return _customer_signed_in(request, user, "phone_code")


def _customer_signed_in(request, user, method: str) -> Response:
    raw = services.create_session(user, request)
    services.claim_guest_data(user, request.guest_key)
    rotate_token(request._request)
    audit("auth.login", user, actor=user, actor_type="staff" if user.is_staff else "customer", request=request, changes={"method": method})
    response = Response({"user": MeSerializer(user).data})
    services.set_auth_cookie(response, raw)
    return response


class GoogleLoginView(APIView):
    """Customer sign-in: the browser posts the ID token it got from Google. Never grants admin access."""

    throttle_scope = "otp"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        s = GoogleLoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return _customer_signed_in(request, google.google_login(s.validated_data["credential"]), "google")


class StaffLoginView(APIView):
    """Staff sign-in with password + authenticator code. Works whether or not customer OTP login is enabled."""

    throttle_scope = "staff_login"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        user = services.staff_login(
            str(data.get("phone", ""))[:20], str(data.get("password", ""))[:256], str(data.get("code", ""))[:10],
            client_ip(request),
        )
        return _staff_signed_in(request, user, "password_authenticator")


def _staff_signed_in(request, user, method: str) -> Response:
    old = getattr(request._request, "auth_session", None)
    if old:
        services.revoke_session(old)  # replace any shop session in this browser
    raw = services.create_session(user, request, staff=True)
    rotate_token(request._request)
    audit("auth.staff_login", user, actor=user, actor_type="staff", request=request, changes={"method": method})
    user.staff_session = True
    response = Response({"user": MeSerializer(user).data})
    services.set_auth_cookie(response, raw, staff=True)
    return response


class StaffOTPRequestView(APIView):
    """Step 1 of staff sign-in: send a code on WhatsApp to a staff number."""

    throttle_scope = "staff_login"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        return Response(services.request_staff_otp(str(data.get("phone", ""))[:20], client_ip(request)))


class StaffOTPVerifyView(APIView):
    """Step 2: the WhatsApp code, plus the authenticator code when the account has one."""

    throttle_scope = "staff_login"

    def get_throttles(self):
        from common.throttling import ScopedRateThrottle

        return [*super().get_throttles(), ScopedRateThrottle()]

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        user = services.verify_staff_otp(str(data.get("phone", ""))[:20], str(data.get("code", ""))[:10],
                                         str(data.get("authenticator_code", ""))[:10], client_ip(request))
        return _staff_signed_in(request, user, "whatsapp_code+authenticator" if user.totp_enabled_at else "whatsapp_code")


class LogoutView(APIView):
    def post(self, request):
        session = getattr(request._request, "auth_session", None)
        if session:
            services.revoke_session(session)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        services.clear_auth_cookie(response)
        return response


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    permission_classes = [IsCustomer]

    def _optional_anonymous(self, request) -> bool:
        """`GET ?optional=1` by a guest → 204 instead of 401 (storefront session probe; no console noise)."""
        return request.method == "GET" and request.query_params.get("optional") == "1" and not request.user.is_authenticated

    def check_permissions(self, request):
        if self._optional_anonymous(request):
            return
        super().check_permissions(request)

    def get(self, request, *args, **kwargs):
        if self._optional_anonymous(request):
            return Response(status=204)
        return super().get(request, *args, **kwargs)

    def get_object(self):
        from .models import CustomerProfile

        CustomerProfile.objects.get_or_create(user=self.request.user)
        return self.request.user


class SessionListView(generics.ListAPIView):
    serializer_class = SessionSerializer
    permission_classes = [IsCustomer]
    pagination_class = None

    def get_queryset(self):
        from django.utils import timezone

        return AuthSession.objects.filter(user=self.request.user, revoked_at__isnull=True, expires_at__gt=timezone.now()).order_by("-last_seen_at")


class SessionRevokeView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk=None):
        if pk is None:
            count = services.revoke_all_sessions(request.user)
            response = Response({"revoked": count})
            services.clear_auth_cookie(response)
            return response
        session = generics.get_object_or_404(AuthSession, pk=pk, user=request.user)
        services.revoke_session(session)
        return Response({"revoked": 1})


class AddressListCreateView(generics.ListCreateAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]
    pagination_class = None

    def get_queryset(self):
        return Address.objects.alive().filter(user=self.request.user)

    def perform_create(self, serializer):
        is_first = not self.get_queryset().exists()
        address = serializer.save(user=self.request.user, is_default=serializer.validated_data.get("is_default") or is_first)
        if address.is_default:
            self.get_queryset().exclude(pk=address.pk).update(is_default=False)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return Address.objects.alive().filter(user=self.request.user)

    def perform_update(self, serializer):
        address = serializer.save()
        if address.is_default:
            self.get_queryset().exclude(pk=address.pk).update(is_default=False)

    def perform_destroy(self, instance):
        instance.soft_delete()
