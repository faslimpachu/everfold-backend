import pytest

from apps.calendars.data.holidays_2027 import load
from apps.calendars.models import Holiday, HolidaySet
from apps.calendars.services import holiday_display, holidays_for_document, resolve_holidays

pytestmark = pytest.mark.django_db


@pytest.fixture
def sets():
    load(HolidaySet, Holiday)


def dates(rows, kind=None):
    return [(r["date"], r["name"]) for r in rows if kind is None or r["kind"] == kind]


def test_india_is_on_by_default_and_kerala_off(sets):
    doc = {"calendar": {"year": 2027}}
    rows = holidays_for_document(doc)
    assert ("2027-01-26", "Republic Day") in dates(rows)
    assert ("2027-10-29", "Diwali") in dates(rows)
    assert not [r for r in rows if r["kind"] == "kerala"]
    assert holiday_display(doc) == {"showNames": True, "highlight": True}


def test_restricted_holidays_only_when_asked(sets):
    base = resolve_holidays(2027, {"india": True})
    assert ("2027-01-01", "New Year's Day") not in dates(base)
    assert ("2027-01-01", "New Year's Day") in dates(resolve_holidays(2027, {"india": True, "restricted": True}))


def test_kerala_adds_state_holidays_without_duplicates(sets):
    rows = resolve_holidays(2027, {"india": True, "kerala": True})
    assert ("2027-04-15", "Vishu") in dates(rows, "kerala")
    assert ("2027-09-12", "Thiruvonam") in dates(rows, "kerala")
    # the same occasion on the same date appears once (national entry wins)
    assert [r["kind"] for r in rows if r["date"] == "2027-01-26"] == ["india"]
    assert len([r for r in rows if r["date"] == "2027-12-25"]) == 1
    # different occasions on one date are both kept
    assert {r["name"] for r in rows if r["date"] == "2027-04-15"} == {"Ram Navami", "Vishu"}
    # tones come from each set
    assert next(r for r in rows if r["name"] == "Vishu")["tone"]["fill"] == "#F0EDE4"
    assert next(r for r in rows if r["name"] == "Holi")["tone"]["text"] == "#A83232"


def test_unverified_and_inactive_entries_stay_hidden(sets):
    rows = resolve_holidays(2027, {"kerala": True})
    names = {r["name"] for r in rows}
    assert "Third Onam" not in names  # reported only by a news source
    assert "Bank closing" not in names  # inactive (bank holiday)
    Holiday.objects.filter(name="Third Onam").update(verification_status="verified")
    assert "Third Onam" in {r["name"] for r in resolve_holidays(2027, {"kerala": True})}


def test_admin_colours_override_defaults(sets):
    HolidaySet.objects.filter(region="IN-KL").update(fill_color="#EEEEEE")
    rows = resolve_holidays(2027, {"kerala": True})
    assert rows[0]["tone"]["fill"] == "#EEEEEE"


def test_unpublished_sets_are_ignored(sets):
    HolidaySet.objects.filter(region="IN-KL").update(is_published=False)
    assert resolve_holidays(2027, {"kerala": True}) == []


def test_legacy_designs_keep_their_single_set(sets):
    hs = HolidaySet.objects.get(region="IN")
    rows = holidays_for_document({"calendar": {"year": 2027, "holidaySetId": hs.pk}})
    assert rows and "tone" not in rows[0]


def test_holiday_endpoint(client, sets):
    r = client.get("/api/v1/calendars/holidays/?year=2027&kerala=1")
    assert r.status_code == 200
    body = r.json()
    assert body["options"] == {"india": True, "kerala": True, "restricted": False}
    assert {s["region"] for s in body["sets"]} == {"IN", "IN-KL"}
    assert client.get("/api/v1/calendars/holidays/").status_code == 400


def test_print_renderer_draws_holiday_tile_and_name(sets):
    from apps.fulfillment.renderer.geometry import compute_grid_primitives

    style = {"fontFamily": "Manrope", "fontWeight": "normal", "fontSize": 9, "headerFontSize": 6, "headerStyle": "short", "textColor": "#222222",
             "headerColor": "#555555", "headerBackground": None, "weekendColor": "#B5475B", "holidayColor": "#C0643C", "eventColor": "#2F5BEA",
             "gridLineColor": None, "dayAlign": "center", "showEventLabels": False}
    el = {"width": 120, "height": 80, "month": 1, "style": style}
    events = [{"title": "Amma's Birthday", "date": "1990-01-14", "color": "#182B3A", "marker": "soft", "recurring": True}]
    ctx = {"year": 2027, "weekStart": 1, "locale": "en", "weekendDays": [0], "events": events,
           "holidays": resolve_holidays(2027, {"india": True}), "holidayDisplay": {"showNames": True, "highlight": True}}
    prims = compute_grid_primitives(el, ctx)
    texts = [p["text"] for p in prims if p["kind"] == "text"]
    assert "Republic Day" in texts and "Amma's Birthday" in texts
    assert any(p.get("fill") == "#FCE9E8" for p in prims)
    ctx["holidayDisplay"] = {"showNames": False, "highlight": False}
    prims = compute_grid_primitives(el, ctx)
    texts = [p["text"] for p in prims if p["kind"] == "text"]
    assert "Republic Day" not in texts and "Amma's Birthday" in texts  # personal names always print
    assert not any(p.get("fill") == "#FCE9E8" for p in prims)
