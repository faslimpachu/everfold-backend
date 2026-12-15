"""Client IP must not be choosable by the client: rate limits and staff lockout depend on it."""
from types import SimpleNamespace

from django.core.cache import cache

from common.security import client_ip

SECRET = "edge-secret-0123456789abcdefghij"


def req(**meta):
    return SimpleNamespace(META={"REMOTE_ADDR": "10.0.0.9", **meta})


def test_without_trusted_proxies_xff_is_ignored(settings):
    settings.TRUSTED_PROXY_HOPS = 0
    settings.EDGE_PROXY_SECRET = ""
    assert client_ip(req(HTTP_X_FORWARDED_FOR="1.2.3.4")) == "10.0.0.9"


def test_one_trusted_hop_uses_the_entry_it_appended(settings):
    settings.TRUSTED_PROXY_HOPS = 1
    settings.EDGE_PROXY_SECRET = ""
    # the visitor forged "6.6.6.6"; the proxy appended the real peer "203.0.113.7"
    assert client_ip(req(HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.7")) == "203.0.113.7"


def test_edge_header_needs_the_secret(settings):
    settings.TRUSTED_PROXY_HOPS = 1
    settings.EDGE_PROXY_SECRET = SECRET
    forged = req(HTTP_X_EDGE_CLIENT_IP="6.6.6.6", HTTP_X_EDGE_PROXY_SECRET="guess", HTTP_X_FORWARDED_FOR="76.76.21.1")
    assert client_ip(forged) == "76.76.21.1"
    real = req(HTTP_X_EDGE_CLIENT_IP="198.51.100.4", HTTP_X_EDGE_PROXY_SECRET=SECRET, HTTP_X_FORWARDED_FOR="76.76.21.1")
    assert client_ip(real) == "198.51.100.4"


def test_rate_limit_cannot_be_dodged_by_changing_x_forwarded_for(settings):
    from django.contrib.auth.models import AnonymousUser

    from common.throttling import AnonRateThrottle

    settings.TRUSTED_PROXY_HOPS = 1
    settings.EDGE_PROXY_SECRET = ""
    cache.clear()

    class ThreePerMinute(AnonRateThrottle):
        rate = "3/min"

    results = []
    for i in range(5):
        request = SimpleNamespace(META={"REMOTE_ADDR": "10.0.0.9", "HTTP_X_FORWARDED_FOR": f"9.9.9.{i}, 203.0.113.7"}, user=AnonymousUser())
        results.append(ThreePerMinute().allow_request(request, None))
    assert results == [True, True, True, False, False]  # one real client despite five forged entries


def test_views_use_client_ip_throttles():
    from apps.accounts.views import OTPRequestView, StaffLoginView
    from common.throttling import ScopedRateThrottle

    for view in (OTPRequestView, StaffLoginView):
        v = view()
        v.request = SimpleNamespace(method="POST")
        assert any(isinstance(t, ScopedRateThrottle) for t in v.get_throttles())
