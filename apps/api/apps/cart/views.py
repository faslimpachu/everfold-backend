from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.designs.models import Design
from apps.shipping.services import validate_state
from common.ownership import owner_q

from . import services
from .models import CartItem


class AddItemSerializer(serializers.Serializer):
    design_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=50, default=1)
    addon_ids = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)


class UpdateItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=50, required=False)
    addon_ids = serializers.ListField(child=serializers.IntegerField(), required=False)


def _user(request):
    return request.user if request.user.is_authenticated else None


class CartView(APIView):
    def get(self, request):
        state = request.query_params.get("state")
        state = validate_state(state) if state else None
        return Response(services.serialize_cart(services.get_cart(request), state=state, user=_user(request)))


class CartItemsView(APIView):
    def post(self, request):
        s = AddItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        design = get_object_or_404(Design.objects.alive().select_related("variant__product").filter(owner_q(request)), public_id=s.validated_data["design_id"])
        cart = services.get_cart(request, create=True)
        services.add_item(cart, design, s.validated_data["quantity"], s.validated_data["addon_ids"])
        return Response(services.serialize_cart(cart, user=_user(request)), status=status.HTTP_201_CREATED)


class CartItemDetailView(APIView):
    def _item(self, request, pk):
        cart = services.get_cart(request)
        return get_object_or_404(CartItem.objects.select_related("variant__product"), pk=pk, cart=cart)

    def patch(self, request, pk):
        item = self._item(request, pk)
        s = UpdateItemSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.update_item(item, s.validated_data.get("quantity"), s.validated_data.get("addon_ids"))
        return Response(services.serialize_cart(item.cart, user=_user(request)))

    def delete(self, request, pk):
        item = self._item(request, pk)
        cart = item.cart
        design = item.design
        item.delete()
        if design.status == "in_cart":
            Design.objects.filter(pk=design.pk).update(status="draft")
        return Response(services.serialize_cart(cart, user=_user(request)))


class CartCouponView(APIView):
    def post(self, request):
        cart = services.get_cart(request, create=True)
        services.apply_coupon(cart, str(request.data.get("code", ""))[:30], user=_user(request))
        return Response(services.serialize_cart(cart, user=_user(request)))

    def delete(self, request):
        cart = services.get_cart(request)
        if cart:
            cart.coupon = None
            cart.save(update_fields=["coupon"])
        return Response(services.serialize_cart(cart, user=_user(request)))
