import json
from datetime import date
from pathlib import Path

from apps.calendars.engine import days_in_month, is_leap_year, marks_for_year, month_grid, weekday_of

FIXTURE = Path(__file__).parent / "fixtures" / "grids.json"


def test_python_engine_matches_typescript_fixture():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert len(data) == 96
    for key, expected in data.items():
        year, month, week_start = (int(p) for p in key.split("-"))
        grid = [[c.day if c else None for c in week] for week in month_grid(year, month, week_start)]
        assert grid == expected, key


def test_weekday_matches_stdlib_for_2027():
    for m in range(1, 13):
        for d in range(1, days_in_month(2027, m) + 1):
            assert weekday_of(2027, m, d) == (date(2027, m, d).weekday() + 1) % 7


def test_leap_years():
    assert not is_leap_year(2027) and is_leap_year(2028) and not is_leap_year(2100) and is_leap_year(2000)


def test_recurring_marks():
    marks = marks_for_year(2027, [{"date": "2000-02-29", "recurring": True}, {"date": "2026-01-01", "recurring": False}])
    assert list(marks) == ["2027-02-28"]
