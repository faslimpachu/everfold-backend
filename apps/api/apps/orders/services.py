from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CustomerProfile
from apps.accounts.services import normalize_phone
from apps.cart.services import cart_items, design_fits_product, get_cart, line_inputs
from apps.cart.pricing import calculate
from apps.designs.models import Design, DesignAsset
from apps.designs.services import create_version
from apps.designs.validation import check_complete, referenced_asset_ids
from apps.shipping.services import validate_pincode, validate_state
from common.exceptions import DomainError

from .models import Order, OrderAddress, OrderItem, OrderStatus, OrderStatusHistory

PENDING_REUSE_WINDOW = timedelta(hours=24)


def _fingerprint(items, address: dict, coupon_code: str | None) -> str:
    payload = {
        "items": [
            [item.design_id, item.design.revision, item.variant_id, item.quantity, sorted(a.pk for a in item.addons.all())] for item in items
        ],
        "address": address,
        "coupon": coupon_code,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def _policy_versions() -> dict:
    """The published policy versions the customer is agreeing to at checkout (consent record)."""
    from apps.cms.models import CMSPage

    return dict(CMSPage.objects.filter(is_policy=True, is_published=True).values_list("slug", "version"))


def create_order_from_cart(request, data: dict) -> tuple[Order, bool]:
    """
    Validate the checkout, re-price everything on the server and create a pending order.
    Returns (order, created). Duplicate submissions (same idempotency key, or the same
    cart + address within 24h) return the existing pending order.
    """
    user = request.user
    key = data["idempotency_key"]
    existing = Order.objects.filter(user=user, idempotency_key=key).first()
    if existing:
        return existing, False

    if not data.get("accept_terms") or not data.get("accept_rights"):
        raise DomainError("Please accept the terms and the photo rights declaration.", code="consent_required")

    addr = data["address"]
    address = {
        "full_name": addr["full_name"].strip(),
        "phone": normalize_phone(addr["phone"]),
        "line1": addr["line1"].strip(),
        "line2": addr.get("line2", "").strip(),
        "landmark": addr.get("landmark", "").strip(),
        "city": addr["city"].strip(),
        "state": validate_state(addr["state"]),
        "pincode": validate_pincode(addr["pincode"]),
    }
    cart = get_cart(request)
    items = list(cart_items(cart)) if cart else []
    if not items:
        raise DomainError("Your cart is empty.", code="empty_cart")
    for item in items:
        product = item.variant.product
        if not item.variant.is_active or not product.is_purchasable:
            raise DomainError(f"{product.name} is no longer available. Please remove it from your cart.", code="product_unavailable")
        problems = check_complete(item.design.document)
        if problems:
            raise DomainError(f"'{item.design.title}' isn't complete.", code="design_incomplete", extra={"details": problems})
        if not design_fits_product(item.design, item.variant):
            raise DomainError(f"'{item.design.title}' can't be printed as {product.name}. Please remove it from your cart.", code="incompatible_product")

    quote = calculate(line_inputs(items), coupon=cart.coupon, state=address["state"], user=user)
    if not quote.shipping_configured:
        raise DomainError("We can't ship to this address yet. Please contact support.", code="shipping_unavailable")
    if quote.coupon_error:
        raise DomainError(quote.coupon_error, code="coupon_not_applicable")
    if quote.total <= 0:
        raise DomainError("Order total must be greater than zero.", code="invalid_total")

    fingerprint = _fingerprint(items, address, quote.coupon_code)
    reuse = Order.objects.filter(
        user=user, cart_fingerprint=fingerprint, status=OrderStatus.PENDING_PAYMENT, created_at__gte=timezone.now() - PENDING_REUSE_WINDOW,
        total=quote.total,
    ).first()
    if reuse:
        return reuse, False

    now = timezone.now()
    priced = {l.key: l for l in quote.lines}
    with transaction.atomic():
        order = Order.objects.create(
            user=user,
            subtotal=quote.subtotal,
            addons_total=quote.addons_total,
            discount_total=quote.discount_total,
            shipping_total=quote.shipping,
            total=quote.total,
            pricing_breakdown=quote.as_dict(),
            coupon_code=quote.coupon_code or "",
            customer_name=data["customer_name"].strip(),
            email=(data.get("email") or "").strip().lower(),
            phone=normalize_phone(data["phone"]),
            whatsapp_opt_in=bool(data.get("whatsapp_opt_in")),
            delivery_instructions=data.get("delivery_instructions", "")[:300],
            terms_accepted_at=now,
            rights_declaration_accepted_at=now,
            policy_versions=_policy_versions(),
            idempotency_key=key,
            cart_fingerprint=fingerprint,
            expected_dispatch_date=(now + timedelta(days=max(i.variant.product.production_days_max for i in items))).date(),
        )
        OrderAddress.objects.create(order=order, **address)
        for item in items:
            design = Design.objects.select_for_update().get(pk=item.design_id)
            version = create_version(design, "order", f"Order {order.number}")
            line = priced[str(item.pk)]
            product = item.variant.product
            OrderItem.objects.create(
                order=order,
                design=design,
                design_version=version,
                product_id_snapshot=product.pk,
                product_name=product.name,
                product_type=product.product_type,
                variant_id_snapshot=item.variant.pk,
                variant_name=item.variant.name,
                sku=item.variant.sku,
                print_spec={**item.variant.page_spec(), "paper": item.variant.paper_type or product.paper_type, "binding": product.binding_type,
                            "pageCount": product.page_count, "formatCode": item.variant.format_code,
                            **({"formatName": item.variant.format.name, "productionSpecs": item.variant.format.production_specs}
                               if item.variant.format_id else {})},
                unit_price=line.unit_price,
                addons=[{"code": a.code, "name": a.name, "price": str(a.price)} for a in item.addons.all()],
                addons_unit=line.addons_unit,
                quantity=line.quantity,
                line_total=line.line_total,
                unit_cost=item.variant.cost_price + sum((a.cost_price for a in item.addons.all()), Decimal("0")),
                design_title=design.title,
                thumbnail_key=design.thumbnail_key,
            )
            DesignAsset.objects.filter(public_id__in=referenced_asset_ids(version.document)).update(used_in_order=True)
        OrderStatusHistory.objects.create(order=order, from_status="", to_status=OrderStatus.PENDING_PAYMENT, actor=user, actor_type="customer",
                                          note="Order placed")
        if not user.full_name:
            user.full_name = order.customer_name
        if not user.email:
            user.email = order.email
        user.save(update_fields=["full_name", "email"])
        profile, _ = CustomerProfile.objects.get_or_create(user=user)
        asked = "whatsapp" in settings.NOTIFICATION_CHANNELS
        if asked and (order.whatsapp_opt_in != profile.whatsapp_opt_in or not profile.whatsapp_opt_in_at):
            # Remember the choice made at checkout (yes or no) as the customer's WhatsApp preference.
            profile.whatsapp_opt_in = order.whatsapp_opt_in
            profile.whatsapp_opt_in_at = now
            profile.save(update_fields=["whatsapp_opt_in", "whatsapp_opt_in_at", "updated_at"])
    return order, True


def clear_ordered_items_from_cart(order: Order) -> None:
    from apps.cart.models import CartItem

    from apps.cart.models import Cart

    design_ids = list(order.items.values_list("design_id", flat=True))
    CartItem.objects.filter(cart__user=order.user, design_id__in=design_ids).delete()
    Design.objects.filter(pk__in=design_ids).update(status="ordered")
    if order.coupon_code:
        # The code has been spent on this order: leaving it on the cart would block the customer's next checkout
        # ("You've already used this code") on a code they can no longer see being applied.
        Cart.objects.filter(user=order.user, coupon__code=order.coupon_code).update(coupon=None)


def order_tracking_url(order: Order) -> str:
    return f"{settings.SITE_URL}/track/{order.tracking_token}"
