"""
Python twin of packages/design-core/src/calendar/engine.ts. Used by the production
renderer. Verified against the TS engine via tests/fixtures/grids.json.
"""
from __future__ import annotations

from dataclasses import dataclass

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "ml": ["ജനുവരി", "ഫെബ്രുവരി", "മാർച്ച്", "ഏപ്രിൽ", "മേയ്", "ജൂൺ", "ജൂലൈ", "ഓഗസ്റ്റ്", "സെപ്റ്റംബർ", "ഒക്ടോബർ", "നവംബർ", "ഡിസംബർ"],
}
MONTHS_SHORT = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "ml": ["ജനു", "ഫെബ്രു", "മാർ", "ഏപ്രി", "മേയ്", "ജൂൺ", "ജൂലൈ", "ഓഗ", "സെപ്റ്റ", "ഒക്ടോ", "നവം", "ഡിസം"],
}
WEEKDAYS = {
    # index 0 = Sunday
    "en": {
        "min": ["S", "M", "T", "W", "T", "F", "S"],
        "short": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "long": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
    },
    "ml": {
        "min": ["ഞാ", "തി", "ചൊ", "ബു", "വ്യാ", "വെ", "ശ"],
        "short": ["ഞായർ", "തിങ്കൾ", "ചൊവ്വ", "ബുധൻ", "വ്യാഴം", "വെള്ളി", "ശനി"],
        "long": ["ഞായർ", "തിങ്കൾ", "ചൊവ്വ", "ബുധൻ", "വ്യാഴം", "വെള്ളി", "ശനി"],
    },
}


@dataclass(frozen=True)
class DayCell:
    date: str
    day: int
    weekday: int  # 0 = Sunday


def is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or year % 400 == 0


def days_in_month(year: int, month: int) -> int:
    if not 1 <= month <= 12:
        raise ValueError(f"Invalid month {month}")
    if month == 2:
        return 29 if is_leap_year(year) else 28
    return 30 if month in (4, 6, 9, 11) else 31


def weekday_of(year: int, month: int, day: int) -> int:
    t = [0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4]
    y = year - 1 if month < 3 else year
    return (y + y // 4 - y // 100 + y // 400 + t[month - 1] + day) % 7


def iso_date(year: int, month: int, day: int) -> str:
    return f"{year:04d}-{month:02d}-{day:02d}"


def parse_iso(value: str) -> tuple[int, int, int] | None:
    try:
        y, m, d = (int(p) for p in value.split("-"))
    except (ValueError, AttributeError):
        return None
    if not 1 <= m <= 12 or not 1 <= d <= days_in_month(y, m):
        return None
    return y, m, d


def month_grid(year: int, month: int, week_start: int = 1) -> list[list[DayCell | None]]:
    total = days_in_month(year, month)
    first = weekday_of(year, month, 1)
    lead = (first - week_start + 7) % 7
    weeks: list[list[DayCell | None]] = []
    week: list[DayCell | None] = [None] * lead
    for d in range(1, total + 1):
        week.append(DayCell(iso_date(year, month, d), d, (first + d - 1) % 7))
        if len(week) == 7:
            weeks.append(week)
            week = []
    if week:
        week.extend([None] * (7 - len(week)))
        weeks.append(week)
    return weeks


def weekday_labels(week_start: int, locale: str = "en", style: str = "short") -> list[str]:
    pack = WEEKDAYS.get(locale, WEEKDAYS["en"])[style]
    return [pack[(i + week_start) % 7] for i in range(7)]


def month_name(month: int, locale: str = "en", short: bool = False) -> str:
    table = MONTHS_SHORT if short else MONTHS
    return table.get(locale, table["en"])[month - 1]


def marks_for_year(year: int, items: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for item in items:
        parsed = parse_iso(item.get("date", ""))
        if not parsed:
            continue
        y, m, d = parsed
        if item.get("recurring"):
            if m == 2 and d == 29 and not is_leap_year(year):
                d = 28
            key = iso_date(year, m, d)
        elif y == year:
            key = item["date"]
        else:
            continue
        out.setdefault(key, []).append(item)
    return out
