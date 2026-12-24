import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("analyze_climate", ROOT / "scripts" / "analyze_climate.py")
analyze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyze)


def days(start, end):
    return [start + timedelta(days=index) for index in range((end - start).days + 1)]


def run_site(monkeypatch, climate, river=(), source_break=None):
    climate_rows = [{"date": day.isoformat(), "precipitation_sum": str(value)} for day, value in climate]
    river_rows = [{"date": day.isoformat(), "river_discharge": str(value)} for day, value in river]
    monkeypatch.setattr(
        analyze, "read_csv_gz", lambda path: climate_rows if path.parent == analyze.CLIMATE_DIR else river_rows
    )
    return analyze.analyze_location({"id": "test"}, source_break)


def test_ordinary_half_month_is_not_drought(monkeypatch):
    # Same rain every day of a year, with small differences between years.
    climate = [
        (day, 2 + (day.year % 5) * 0.2) for day in days(date(1994, 1, 1), date(2025, 12, 15))
    ]
    result = run_site(monkeypatch, climate)
    assert result["climatology"]["month_to_date"]["through_day"] == 15
    assert result["latest"]["spi1"] > -1.5
    # 2020 has the same daily rain as 2025, so the same period gets the same total.
    one_month, three_month = analyze.month_to_date_climatology(
        [{"date": day.isoformat(), "precipitation_sum": str(value)} for day, value in climate], 2025, 12, 15
    )
    assert one_month[2020 - 1994] == pytest.approx(15 * 2)
    assert three_month[2020 - 1994] == pytest.approx((31 + 30 + 15) * 2)


def test_full_month_uses_the_full_month_climatology(monkeypatch):
    climate = [(day, 2 + day.year % 5) for day in days(date(1994, 1, 1), date(2025, 11, 30))]
    assert run_site(monkeypatch, climate)["climatology"]["month_to_date"] is None


def test_month_to_date_crosses_the_year_boundary():
    rows = [{"date": day.isoformat(), "precipitation_sum": "1"} for day in days(date(1994, 1, 1), date(1996, 3, 1))]
    one_month, three_month = analyze.month_to_date_climatology(rows, 2026, 1, 10)
    assert one_month == [10, 10, 10]
    assert three_month == [71, 71]  # 1994 has no preceding November and December


def test_unreported_days_are_not_dry_days():
    rows = [
        {"date": "2026-12-01", "precipitation_sum": "5"},
        {"date": "2026-12-02", "precipitation_sum": "0"},
        {"date": "2026-12-03", "precipitation_sum": ""},
    ]
    assert [row["date"] for row in analyze.drop_unreported_days(rows)] == ["2026-12-01", "2026-12-02"]


def steady_river(start=date(1997, 1, 1), end=date(2025, 12, 10)):
    """Large river between 5000 and 9000 m3/s, like the White Nile."""
    return [(day, 5000 + 4000 * ((day.timetuple().tm_yday * 7) % 365) / 365) for day in days(start, end)]


def dry_climate():
    return [(day, 0) for day in days(date(1994, 1, 1), date(2025, 12, 10))]


def test_ordinary_flow_in_a_large_river_is_not_a_flood(monkeypatch):
    river = steady_river()
    river[-1] = (river[-1][0], 7000)
    latest = run_site(monkeypatch, dry_climate(), river)["latest"]
    assert latest["river_status"] == "used"
    assert latest["flood_level"] == "low"


def test_record_flow_is_an_extreme_flood(monkeypatch):
    river = steady_river()
    river[-1] = (river[-1][0], 9500)
    assert run_site(monkeypatch, dry_climate(), river)["latest"]["flood_level"] == "extreme"


def test_light_rain_in_a_desert_is_not_a_flood():
    assert analyze.rain_rank(9.9, [0.0] * 1000) == 0
    assert analyze.rain_rank(10.0, [0.0] * 1000) == 1


def test_river_status_explains_why_a_series_is_not_used():
    as_of = date(2025, 12, 10)
    river = steady_river()
    assert analyze.river_status([], as_of) == "no_series"
    assert analyze.river_status(river, as_of) == "used"
    assert analyze.river_status(river[:-11], as_of) == "stale"
    assert analyze.river_status([(day, 0.5) for day, _ in river], as_of) == "weak_channel"
    drying = [(day, value * 0.8 ** (day.year - 1997)) for day, value in river]
    assert analyze.river_status(drying, as_of) == "unstable_record"


def test_source_break_needs_most_rivers_to_step_together():
    switch = date(2025, 12, 5)

    def stepped(series):
        return [(day, value * 0.3 if day >= switch else value) for day, value in series]

    calm = {name: [(day, 100.0) for day in days(date(2023, 12, 1), date(2025, 12, 10))] for name in "abcd"}
    assert analyze.find_source_break(calm) is None
    assert analyze.find_source_break({**calm, "a": stepped(calm["a"])}) is None
    assert analyze.find_source_break({name: stepped(series) for name, series in calm.items()}) == switch


def test_values_after_a_source_break_are_ignored(monkeypatch):
    river = steady_river()
    river[-3:] = [(day, 1.0) for day, _ in river[-3:]]
    result = run_site(monkeypatch, dry_climate(), river, source_break=river[-3][0])
    assert result["latest"]["river_discharge_date"] == river[-4][0].isoformat()
    assert result["daily_recent"][-1]["river_discharge_m3s"] is None


def test_map_contains_every_catalog_country():
    catalog = json.loads((ROOT / "data" / "catalog" / "locations.json").read_text(encoding="utf-8"))
    geo = json.loads((ROOT / "data" / "geo" / "igad_countries.geojson").read_text(encoding="utf-8"))
    members = {item["properties"]["name"] for item in geo["features"] if item["properties"]["igad_member"]}
    assert {item["country"] for item in catalog["locations"]} <= members


def test_source_break_ignores_gaps_in_the_archive():
    # Two missing months, with twice the flow afterwards, are not a one-day step.
    before = [(day, 100.0) for day in days(date(2024, 1, 1), date(2025, 5, 31))]
    after = [(day, 200.0) for day in days(date(2025, 8, 1), date(2025, 12, 10))]
    assert analyze.find_source_break({name: before + after for name in "abcd"}) is None


def test_source_break_ignores_one_bad_day():
    bad = date(2025, 11, 1)
    series = [(day, 30.0 if day == bad else 100.0) for day in days(date(2025, 1, 1), date(2025, 12, 10))]
    assert analyze.find_source_break({name: series for name in "abcd"}) is None
    # On the last day it cannot be confirmed yet, so the value is not trusted.
    until_bad = [item for item in series if item[0] <= bad]
    assert analyze.find_source_break({name: until_bad for name in "abcd"}) == bad


def test_site_without_rainfall_stops_the_analysis(monkeypatch):
    with pytest.raises(ValueError, match="No rainfall"):
        run_site(monkeypatch, [(day, "") for day in days(date(2025, 1, 1), date(2025, 2, 1))])
