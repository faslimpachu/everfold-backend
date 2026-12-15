"""DRF throttles keyed on the real client IP (see common.security.client_ip).

DRF's own get_ident() trusts X-Forwarded-For unless NUM_PROXIES is set, and then uses the whole header
as the key, so a client could pick a new key on every request. These classes use client_ip() instead.
"""
from rest_framework import throttling

from .security import client_ip


class _ClientIPMixin:
    def get_ident(self, request):
        return client_ip(request) or "unknown"


class AnonRateThrottle(_ClientIPMixin, throttling.AnonRateThrottle):
    pass


class UserRateThrottle(_ClientIPMixin, throttling.UserRateThrottle):
    pass


class ScopedRateThrottle(_ClientIPMixin, throttling.ScopedRateThrottle):
    pass
