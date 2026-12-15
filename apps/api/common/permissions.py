"""Role-based permissions for the admin dashboard."""
from __future__ import annotations

from rest_framework.permissions import BasePermission

SUPER_ADMIN = "super_admin"
ADMIN = "admin"
ORDER_MANAGER = "order_manager"
PRODUCTION_MANAGER = "production_manager"
CONTENT_MANAGER = "content_manager"

STAFF_ROLES = [
    (SUPER_ADMIN, "Super Admin"),
    (ADMIN, "Admin"),
    (ORDER_MANAGER, "Order Manager"),
    (PRODUCTION_MANAGER, "Production Manager"),
    (CONTENT_MANAGER, "Content Manager"),
]

ALL_PERMISSIONS = {
    "dashboard.view",
    "orders.view",
    "orders.manage",
    "payments.refund",
    "customers.view",
    "customers.manage",
    "products.manage",
    "templates.manage",
    "cms.manage",
    "coupons.manage",
    "fulfillment.view",
    "fulfillment.manage",
    "shipping.manage",
    "notifications.manage",
    "reports.view",
    "audit.view",
    "settings.manage",
    "staff.manage",
}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    SUPER_ADMIN: set(ALL_PERMISSIONS),
    ADMIN: ALL_PERMISSIONS - {"staff.manage"},
    ORDER_MANAGER: {
        "dashboard.view", "orders.view", "orders.manage", "customers.view", "customers.manage",
        "fulfillment.view", "shipping.manage", "notifications.manage", "reports.view",
    },
    PRODUCTION_MANAGER: {"dashboard.view", "orders.view", "fulfillment.view", "fulfillment.manage", "shipping.manage"},
    CONTENT_MANAGER: {"dashboard.view", "products.manage", "templates.manage", "cms.manage", "coupons.manage"},
}


def user_permissions(user) -> set[str]:
    """Admin permissions of a signed-in user. Only a staff sign-in session (WhatsApp code / authenticator) grants any:
    a staff member signed in on the shop with a customer code is treated as a customer."""
    if not user or not user.is_authenticated or not user.is_active or not user.is_staff:
        return set()
    if not getattr(user, "staff_session", False):
        return set()
    if user.is_superuser:
        return set(ALL_PERMISSIONS)
    return set(ROLE_PERMISSIONS.get(user.staff_role or "", set()))


def has_perm(user, perm: str) -> bool:
    return perm in user_permissions(user)


class StaffPermission(BasePermission):
    """
    Views declare `required_permission` (str) or `permission_map` ({action/method: perm}).
    Read-only methods fall back to `read_permission` when set.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        perms = user_permissions(request.user)
        if not perms:
            return False
        action = getattr(view, "action", None) or request.method.lower()
        mapping = getattr(view, "permission_map", {}) or {}
        required = mapping.get(action) or mapping.get(request.method.lower())
        if not required and request.method in ("GET", "HEAD", "OPTIONS"):
            required = getattr(view, "read_permission", None)
        required = required or getattr(view, "required_permission", None)
        return bool(required) and required in perms


class IsCustomer(BasePermission):
    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated and request.user.is_active)
