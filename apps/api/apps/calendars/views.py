from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Holiday, HolidaySet
from .services import DEFAULT_OPTIONS, resolve_holidays, set_tone


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "date", "name", "name_local", "is_public"]


class HolidaySetSerializer(serializers.ModelSerializer):
    class Meta:
        model = HolidaySet
        fields = ["id", "code", "name", "region", "year", "version", "description", "source_note"]


def published_sets():
    return HolidaySet.objects.filter(is_published=True, is_active=True)


class HolidaySetListView(APIView):
    def get(self, request):
        qs = published_sets()
        if request.query_params.get("year"):
            qs = qs.filter(year=request.query_params["year"])
        return Response({"results": HolidaySetSerializer(qs, many=True).data})


class HolidaySetDetailView(APIView):
    def get(self, request, pk):
        hs = get_object_or_404(published_sets(), pk=pk)
        return Response({**HolidaySetSerializer(hs).data, "holidays": HolidaySerializer(hs.holidays.all(), many=True).data})


def _flag(value, default: bool) -> bool:
    if value is None:
        return default
    return str(value).lower() in ("1", "true", "yes", "on")


class HolidayCalendarView(APIView):
    """GET /calendars/holidays/?year=2027&india=1&kerala=0&restricted=0: what the calendar will print."""

    def get(self, request):
        try:
            year = int(request.query_params.get("year", ""))
        except ValueError:
            return Response({"detail": "year is required"}, status=400)
        q = request.query_params
        options = {k: _flag(q.get(k), DEFAULT_OPTIONS[k]) for k in ("india", "kerala", "restricted")}
        sets = HolidaySet.objects.filter(year=year, is_published=True, is_active=True, region__in=["IN", "IN-KL"])
        return Response({
            "year": year,
            "options": options,
            "sets": [{"region": s.region, "name": s.name, "source_note": s.source_note, "tone": set_tone(s),
                      "default_enabled": s.default_enabled} for s in sets],
            "holidays": resolve_holidays(year, options),
        })
