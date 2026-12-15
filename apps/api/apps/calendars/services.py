"""
Holiday resolution shared by the editor API and the print renderer, so the PDF shows exactly the
holidays the customer previewed.
"""
from __future__ import annotations

from .models import Holiday, HolidaySet

DEFAULT_OPTIONS = {"india": True, "kerala": False, "restricted": False, "showNames": True, "highlight": True}

# Built-in colours per region (geometry.ts HOLIDAY_TONES); a set's own colours win.
DEFAULT_TONES = {
    "IN": {"fill": "#FCE9E8", "border": "#E7B7B4", "text": "#A83232", "label": "#9E3434"},
    "IN-KL": {"fill": "#F0EDE4", "border": "#DDD3BD", "text": "#78633D", "label": "#78633D"},
}
REGION_KIND = {"IN": "india", "IN-KL": "kerala"}


def holiday_options(calendar: dict) -> dict:
    return {**DEFAULT_OPTIONS, **(calendar.get("holidays") or {})}


def set_tone(hs: HolidaySet) -> dict:
    base = DEFAULT_TONES.get(hs.region, DEFAULT_TONES["IN"])
    return {
        "fill": hs.fill_color or base["fill"],
        "border": hs.border_color or base["border"],
        "text": hs.text_color or base["text"],
        "label": hs.label_color or base["label"],
    }


def resolve_holidays(year: int, options: dict) -> list[dict]:
    """Verified, active holidays of the published sets the options switch on. National first, then
    Kerala; a Kerala entry for the same occasion on the same date is dropped (no duplicates)."""
    regions = [r for r, kind in REGION_KIND.items() if options.get(kind)]
    if not regions:
        return []
    sets = {hs.pk: hs for hs in HolidaySet.objects.filter(year=year, region__in=regions, is_published=True, is_active=True)}
    rows = Holiday.objects.filter(holiday_set_id__in=sets, verification_status="verified", is_active=True).order_by("date", "id")
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for region in regions:  # IN before IN-KL
        for h in rows:
            hs = sets[h.holiday_set_id]
            if hs.region != region:
                continue
            if h.category == "restricted" and not options.get("restricted"):
                continue
            key = (h.date.isoformat(), h.occasion or h.label.strip().lower())
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "date": h.date.isoformat(),
                "name": h.label,
                "fullName": h.name,
                "kind": REGION_KIND.get(region, "other"),
                "category": h.category,
                "notes": h.notes,
                "source": h.source,
                "tone": set_tone(hs),
            })
    out.sort(key=lambda m: (m["date"], 0 if m["kind"] == "india" else 1))
    return out


def holidays_for_document(document: dict) -> list[dict]:
    """Holidays to draw for a saved design. Older designs that picked one set keep exactly that set."""
    cal = document.get("calendar") or {}
    if "holidays" not in cal and cal.get("holidaySetId"):
        return [{"date": h.date.isoformat(), "name": h.name}
                for h in Holiday.objects.filter(holiday_set_id=cal["holidaySetId"], holiday_set__is_published=True)]
    return resolve_holidays(int(cal.get("year") or 0), holiday_options(cal))


def holiday_display(document: dict) -> dict:
    opts = holiday_options(document.get("calendar") or {})
    return {"showNames": bool(opts["showNames"]), "highlight": bool(opts["highlight"])}
