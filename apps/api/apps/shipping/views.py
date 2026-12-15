from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ShippingRate


class ShippingSummaryView(APIView):
    """Public summary for marketing copy: the standard all-India charge and the free-delivery quantity, if any."""

    permission_classes = [AllowAny]

    def get(self, request):
        active = ShippingRate.objects.filter(is_active=True, states=[])
        standard = active.filter(min_items=0, min_subtotal=0).order_by("-priority").first()
        free = active.filter(rate=0, min_items__gt=0).order_by("min_items").first()
        return Response({
            "flat": str(standard.rate) if standard else None,
            "free_from_items": free.min_items if free else None,
            "days": [standard.estimated_days_min, standard.estimated_days_max] if standard else None,
        })
