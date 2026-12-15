import pytest

pytestmark = pytest.mark.django_db


def test_filter_by_format_code(client):
    """`?format=` is a template filter, not DRF's renderer override (regression: it used to 404)."""
    res = client.get("/api/v1/templates/?format=A4P")
    assert res.status_code == 200
    data = res.json()
    assert data and all(t["format_code"] == "A4P" for t in data)
    assert client.get("/api/v1/templates/?format=NOPE").json() == []
