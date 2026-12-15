from __future__ import annotations

from django.db.models import Count, Max, Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from common.exceptions import DomainError
from common.permissions import STAFF_ROLES, StaffPermission

from .models import CustomerProfile, User
from .serializers import SupportInteractionSerializer
from .services import normalize_phone, revoke_all_sessions


class CustomerListSerializer(serializers.ModelSerializer):
    order_count = serializers.IntegerField(read_only=True)
    total_spent = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    last_order_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "phone", "email", "full_name", "is_active", "is_staff", "staff_role", "date_joined", "last_login", "order_count",
                  "total_spent", "last_order_at"]


class AdminCustomerListView(generics.ListAPIView):
    permission_classes = [StaffPermission]
    required_permission = "customers.view"
    serializer_class = CustomerListSerializer

    def get_queryset(self):
        qs = User.objects.annotate(
            order_count=Count("orders", filter=Q(orders__payment_status="paid"), distinct=True),
            total_spent=Sum("orders__total", filter=Q(orders__payment_status="paid")),
            last_order_at=Max("orders__placed_at"),
        ).order_by("-date_joined")
        q = self.request.query_params.get("q", "").strip()[:80]
        if q:
            digits = "".join(ch for ch in q if ch.isdigit())
            cond = Q(full_name__icontains=q) | Q(email__icontains=q)
            if len(digits) >= 4:
                cond |= Q(phone__contains=digits[-10:])
            qs = qs.filter(cond)
        if self.request.query_params.get("staff") == "1":
            qs = qs.filter(is_staff=True)
        return qs


class AdminCustomerDetailView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "customers.manage"
    read_permission = "customers.view"

    def get(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        profile, _ = CustomerProfile.objects.get_or_create(user=user)
        orders = user.orders.order_by("-created_at")[:50]
        return Response({
            **CustomerListSerializer(User.objects.filter(pk=pk).annotate(
                order_count=Count("orders", filter=Q(orders__payment_status="paid"), distinct=True),
                total_spent=Sum("orders__total", filter=Q(orders__payment_status="paid")),
                last_order_at=Max("orders__placed_at")).get()).data,
            "profile": {"whatsapp_opt_in": profile.whatsapp_opt_in, "marketing_opt_in": profile.marketing_opt_in, "notes": profile.notes},
            "addresses": [{"id": a.pk, "full_name": a.full_name, "line1": a.line1, "city": a.city, "state": a.state, "pincode": a.pincode}
                          for a in user.addresses.filter(deleted_at__isnull=True)],
            "orders": [{"number": o.number, "status": o.get_status_display(), "payment_status": o.payment_status, "total": str(o.total),
                        "placed_at": o.placed_at} for o in orders],
            "support": SupportInteractionSerializer(user.support_interactions.all()[:50], many=True).data,
        })

    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        changes = {}
        if "is_active" in request.data:
            user.is_active = bool(request.data["is_active"])
            changes["is_active"] = user.is_active
            if not user.is_active:
                revoke_all_sessions(user)
        if "notes" in request.data:
            profile, _ = CustomerProfile.objects.get_or_create(user=user)
            profile.notes = str(request.data["notes"])[:5000]
            profile.save()
            changes["notes"] = "updated"
        user.save()
        audit("customer.updated", user, request=request, changes=changes)
        return self.get(request, pk)


class AdminSupportCreateView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "customers.manage"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        s = SupportInteractionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(customer=user, created_by=request.user)
        return Response(s.data, status=201)


class AdminStaffView(APIView):
    """Super Admin: grant/revoke staff roles by phone number."""

    permission_classes = [StaffPermission]
    required_permission = "staff.manage"

    def get(self, request):
        staff = User.objects.filter(is_staff=True).order_by("full_name")
        return Response({"roles": [{"value": v, "label": l} for v, l in STAFF_ROLES],
                         "results": [{"id": u.pk, "phone": u.phone, "full_name": u.full_name, "staff_role": u.staff_role, "is_active": u.is_active}
                                     for u in staff]})

    def post(self, request):
        phone = normalize_phone(str(request.data.get("phone", "")))
        role = str(request.data.get("staff_role", ""))
        if role and role not in dict(STAFF_ROLES):
            raise DomainError("Unknown role", code="invalid_role")
        user, _ = User.objects.get_or_create(phone=phone)
        if user.pk == request.user.pk and role != "super_admin":
            raise DomainError("You cannot remove your own Super Admin role.", code="self_demotion")
        user.is_staff = bool(role)
        user.staff_role = role
        if request.data.get("full_name"):
            user.full_name = str(request.data["full_name"])[:120]
        user.save()
        revoke_all_sessions(user)  # force re-login with new permissions
        audit("staff.role_changed", user, request=request, changes={"role": role})
        return self.get(request)



