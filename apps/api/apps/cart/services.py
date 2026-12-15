from __future__ import annotations

from django.db import IntegrityError, transaction

from apps.catalog.models import ProductAddOn
from apps.designs.models import Design
from apps.designs.validation import check_complete
from common.exceptions import DomainError
from common.storage import private_storage

from .models import Cart, CartItem, Coupon
from .pricing import LineInput, calculate


def get_cart(request, create: bool = False) -> Cart | None:
    if request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.get_or_create(user=request.user, defaults={"guest_key": None})
            return cart
        return Cart.objects.filter(user=request.user).first()
    if create:
        key = request.ensure_guest_key()
        cart, _ = Cart.objects.get_or_create(user=None, guest_key=key)
        return cart
    if request.guest_key:
        return Cart.objects.filter(user__isnull=True, guest_key=request.guest_key).first()
    return None


def cart_items(cart: Cart):
    return (
        cart.items.select_related("design", "variant", "variant__product")
        .prefetch_related("addons")
        .filter(design__deleted_at__isnull=True)
    )


def line_inputs(items) -> list[LineInput]:
    return [
        LineInput(key=str(item.pk), unit_price=item.variant.price, addons=[(a.code, a.name, a.price) for a in item.addons.all()], quantity=item.quantity)
        for item in items
    ]


def quote_cart(cart: Cart | None, *, state: str | None = None, user=None):
    items = list(cart_items(cart)) if cart else []
    return items, calculate(line_inputs(items), coupon=cart.coupon if cart else None, state=state, user=user)


def _validate_addons(product, addon_ids: list[int]) -> list[ProductAddOn]:
    addons = list(ProductAddOn.objects.filter(pk__in=addon_ids, is_active=True, products=product))
    if len(addons) != len(set(addon_ids)):
        raise DomainError("One of the selected add-ons isn't available for this product.", code="invalid_addon")
    return addons


def design_fits_product(design, variant) -> bool:
    """A design started from a template may only be ordered as a product that template is offered as, in its format."""
    tv = design.template_version
    if tv is None:
        return True  # blank-canvas designs are made for their own product
    from apps.design_templates.compat import is_compatible

    return tv.template.format_code == variant.format_code and is_compatible(tv.template, variant.product)


def add_item(cart: Cart, design: Design, quantity: int, addon_ids: list[int]) -> CartItem:
    variant = design.variant
    if variant is None or design.kind != "customer":
        raise DomainError("This design isn't linked to a product and can't be ordered.", code="not_orderable")
    if not variant.is_active or not variant.product.is_purchasable:
        raise DomainError("This product is not available right now.", code="product_unavailable")
    problems = check_complete(design.document)
    if problems:
        raise DomainError("Your design isn't complete yet.", code="design_incomplete", extra={"details": problems})
    if not design_fits_product(design, variant):
        raise DomainError("This design can't be printed as the selected product.", code="incompatible_product")
    addons = _validate_addons(variant.product, addon_ids)
    with transaction.atomic():
        item, created = CartItem.objects.get_or_create(cart=cart, design=design, defaults={"variant": variant, "quantity": quantity})
        if not created:
            item.quantity = quantity
            item.variant = variant
            item.save()
        item.addons.set(addons)
        if design.status == "draft":
            Design.objects.filter(pk=design.pk).update(status="in_cart")
    return item


def update_item(item: CartItem, quantity: int | None, addon_ids: list[int] | None) -> CartItem:
    if quantity is not None:
        item.quantity = quantity
        item.save(update_fields=["quantity", "updated_at"])
    if addon_ids is not None:
        item.addons.set(_validate_addons(item.variant.product, addon_ids))
    return item


def apply_coupon(cart: Cart, code: str, user=None) -> str | None:
    coupon = Coupon.objects.filter(code=(code or "").strip().upper()).first()
    if coupon is None:
        raise DomainError("This code isn't valid.", code="invalid_coupon")
    items, quote = quote_cart(cart, user=user)
    cart.coupon = coupon
    _, quote = quote_cart(cart, user=user)
    if quote.coupon_error:
        raise DomainError(quote.coupon_error, code="coupon_not_applicable")
    cart.save(update_fields=["coupon", "updated_at"])
    return None


def merge_guest_cart(user, guest_key: str) -> None:
    guest = Cart.objects.filter(user__isnull=True, guest_key=guest_key).first()
    if not guest:
        return
    with transaction.atomic():
        cart, _ = Cart.objects.get_or_create(user=user, defaults={"guest_key": None})
        for item in guest.items.all():
            try:
                with transaction.atomic():
                    moved = CartItem.objects.create(cart=cart, design=item.design, variant=item.variant, quantity=item.quantity)
                    moved.addons.set(item.addons.all())
            except IntegrityError:
                continue
        if guest.coupon and not cart.coupon:
            cart.coupon = guest.coupon
            cart.save(update_fields=["coupon"])
        guest.delete()


def serialize_cart(cart: Cart | None, *, state: str | None = None, user=None) -> dict:
    items, quote = quote_cart(cart, state=state, user=user)
    priced = {l.key: l for l in quote.lines}
    storage = private_storage()
    return {
        "items": [
            {
                "id": item.pk,
                "quantity": item.quantity,
                "design": {
                    "id": str(item.design.public_id),
                    "title": item.design.title,
                    "thumbnail_url": storage.signed_url(item.design.thumbnail_key) if item.design.thumbnail_key else None,
                },
                "product": {"id": item.variant.product_id, "name": item.variant.product.name, "slug": item.variant.product.slug},
                "variant": {"id": item.variant.pk, "name": item.variant.name,
                            "compare_at_price": str(item.variant.compare_at_price) if item.variant.compare_at_price else None},
                "addons": [{"id": a.pk, "code": a.code, "name": a.name, "price": str(a.price)} for a in item.addons.all()],
                "available_addons": [
                    {"id": a.pk, "code": a.code, "name": a.name, "price": str(a.price)}
                    for a in item.variant.product.addons.filter(is_active=True)
                ],
                "unit_price": str(priced[str(item.pk)].unit_price),
                "addons_unit": str(priced[str(item.pk)].addons_unit),
                "line_total": str(priced[str(item.pk)].line_total),
            }
            for item in items
        ],
        "coupon": cart.coupon.code if cart and cart.coupon else None,
        "quote": quote.as_dict(),
    }
