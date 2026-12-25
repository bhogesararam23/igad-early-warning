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


def rain_table(end, value=lambda year, month: 40 + 10 * ((year + 2) % 5)):
    """Monthly rain from 1993 to the given month."""
    last = end[0] * 12 + end[1]
    return {
        (index // 12, index % 12 + 1): float(value(index // 12, index % 12 + 1)) for index in range(1993 * 12, last)
    }


def run_site(monkeypatch, climate, river=(), source_break=None, rain=None, ndvi=None):
    climate_rows = [{"date": day.isoformat(), "precipitation_sum": str(value)} for day, value in climate]
    river_rows = [{"date": day.isoformat(), "river_discharge": str(value)} for day, value in river]
    monkeypatch.setattr(
        analyze, "read_csv_gz", lambda path: climate_rows if path.parent == analyze.CLIMATE_DIR else river_rows
    )
    return analyze.analyze_location({"id": "test"}, rain or rain_table((2025, 11)), ndvi, source_break)


def test_drought_uses_the_last_complete_month(monkeypatch):
    rain = rain_table((2025, 11))
    rain.update({(2025, month): 1.0 for month in (9, 10, 11)})
    latest = run_site(monkeypatch, dry_climate(), rain=rain)["latest"]
    assert latest["as_of"] == "2025-12-10"
    assert latest["drought_month"] == "2025-11"
    assert latest["drought_level"] == "extreme"
    assert latest["rain_3month_mm"] == 3
    assert latest["rain_3month_normal_mm"] == 180
    assert latest["spi12"] > latest["spi3"]


def test_ordinary_season_is_not_drought(monkeypatch):
    assert run_site(monkeypatch, dry_climate())["latest"]["drought_level"] == "low"


def test_old_rainfall_leaves_drought_unknown(monkeypatch):
    latest = run_site(monkeypatch, dry_climate(), rain=rain_table((2025, 9)))["latest"]
    assert latest["drought_level"] == "unknown"
    assert latest["spi3"] is None
    assert latest["overall_level"] == latest["flood_level"]


def test_a_missing_month_is_not_a_dry_month():
    rain = rain_table((2025, 11))
    del rain[(2025, 10)]
    series, _ = analyze.drought_record(rain)
    assert series[-1]["spi1"] is not None
    assert series[-1]["spi3"] is None
    assert series[-1]["drought_level"] == "unknown"


def test_three_month_total_crosses_the_year_boundary():
    rain = {(2024, 11): 1.0, (2024, 12): 2.0, (2025, 1): 4.0}
    assert analyze.accumulated(rain, (2025, 1), 3) == 7
    assert analyze.accumulated(rain, (2024, 12), 3) is None


def test_vegetation_is_compared_with_the_same_month():
    ndvi = {(year, month): 0.5 + 0.01 * (year % 5) + 0.02 * month for year in range(2002, 2026) for month in (10, 11)}
    assert analyze.vegetation_summary(ndvi, "2025-11")["vegetation_status"] == "below"
    ndvi[(2025, 11)] = 1.0
    assert analyze.vegetation_summary(ndvi, "2025-11")["vegetation_status"] == "above"
    assert analyze.vegetation_summary(ndvi, "2025-12")["vegetation_status"] == "no_data"
    assert analyze.vegetation_summary({}, "2025-11")["vegetation_status"] == "no_data"


def test_vegetation_never_changes_a_level(monkeypatch):
    ndvi = {(year, 11): 0.5 + 0.01 * (year % 5) for year in range(2002, 2026)}
    ndvi[(2025, 11)] = 0.05
    latest = run_site(monkeypatch, dry_climate(), ndvi=ndvi)["latest"]
    assert latest["vegetation_status"] == "below"
    assert latest["overall_level"] == "low"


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


def test_fading_rain_total_halves_each_day_and_needs_known_days():
    start = date(2020, 1, 1)
    series = [(start + timedelta(days=offset), 0.0) for offset in range(10)]
    series[7] = (series[7][0], 40.0)
    totals = analyze.fading_totals(series)
    assert totals[start + timedelta(days=9)] == 10
    assert start + timedelta(days=6) not in totals
    gaps = [(day, None if index in (2, 3, 4) else value) for index, (day, value) in enumerate(series)]
    assert start + timedelta(days=9) not in analyze.fading_totals(gaps)


def area_rain(last_days):
    """Dry record around the site, ending with the given daily values."""
    record = [(day, 1.0) for day, _ in dry_climate()]
    for back, value in enumerate(reversed(last_days)):
        record[-1 - back] = (record[-1 - back][0], value)
    return record


def test_second_rain_source_confirms_a_warning_but_never_changes_it(monkeypatch):
    climate = dry_climate()
    climate[-1] = (climate[-1][0], 80)

    def latest(record):
        rows = [{"date": day.isoformat(), "precipitation_sum": str(value)} for day, value in climate]
        monkeypatch.setattr(analyze, "read_csv_gz", lambda path: rows if path.parent == analyze.CLIMATE_DIR else [])
        return analyze.analyze_location({"id": "test"}, rain_table((2025, 11)), area_rain=record)["latest"]

    results = {
        "confirmed": latest(area_rain([30.0, 1.0])),
        "not_confirmed": latest(area_rain([2.0, 2.0])),
        "no_data": latest(area_rain([None] * 6)),
    }
    for expected, result in results.items():
        assert result["flood_confirmation"] == expected
        assert result["flood_level"] == result["overall_level"] == "extreme"
    # The newest day may be the one with the rain, so without it the warning is not called doubtful.
    assert latest(area_rain([2.0, None]))["flood_confirmation"] == "no_data"
    assert latest(area_rain([30.0, None]))["flood_confirmation"] == "confirmed"
    assert latest(None)["flood_confirmation"] == "no_data"
    assert results["confirmed"]["area_rain_3day_mm"] == 32


def test_confirmation_is_only_given_to_rain_warnings():
    assert analyze.flood_confirmation(0.5, 0.0, "unusual") is None
    assert analyze.flood_confirmation(0.96, 0.995, "ordinary") == "river"
    assert analyze.flood_confirmation(0.995, 0.96, "ordinary") == "not_confirmed"


def forecast_runs(newest):
    runs = [date(year, month, day) for year in range(2001, 2024) for month in range(1, 13) for day in (1, 11, 21)]
    return [(run, 5.0) for run in runs] + [(date(2025, 12, 31), newest)]


def outlook_totals(value):
    return {run - timedelta(days=1): value for run, _ in forecast_runs(0)}


def test_flood_outlook_needs_unusual_rain_and_ends_after_five_days():
    totals = outlook_totals(1.0)
    day = date(2025, 12, 31)
    as_of = date(2025, 12, 29)
    raised = analyze.flood_outlook(forecast_runs(40.0), totals, as_of)
    assert raised == {
        "flood_outlook": "raised",
        "flood_outlook_from": "2025-12-31",
        "flood_outlook_until": "2026-01-04",
        "flood_outlook_score": 1.0,
        "forecast_rain_mm": 40.0,
    }
    assert analyze.flood_outlook(forecast_runs(5.0), totals, as_of)["flood_outlook"] == "not_raised"
    # Rare for the site, but too little rain for a flood.
    assert analyze.flood_outlook(forecast_runs(7.0), totals, as_of)["flood_outlook"] == "not_raised"
    # Ground that is already wet counts as well.
    wet = {**totals, day - timedelta(days=1): 30.0}
    assert analyze.flood_outlook(forecast_runs(5.0), wet, as_of)["flood_outlook"] == "raised"

    missing = {key: value for key, value in totals.items() if key != day - timedelta(days=1)}
    for result in (
        analyze.flood_outlook([], totals, as_of),
        analyze.flood_outlook(forecast_runs(40.0), missing, as_of),
        analyze.flood_outlook(forecast_runs(None), totals, as_of),
        analyze.flood_outlook(forecast_runs(40.0), totals, date(2026, 1, 4)),
    ):
        assert result["flood_outlook"] == "no_data"
        assert result["flood_outlook_until"] is None


def test_flood_outlook_ranks_against_fixed_past_runs_only():
    newest = date(2026, 1, 3)
    amounts = {day: 1.0 for day, _ in forecast_runs(0)[:-1]}
    amounts |= {date(2023, 1, 2): 99.0, date(2024, 1, 1): 99.0, newest: 2.0}
    assert analyze.outlook_scores(amounts)[newest] == 1.0
    # A half-built table must not raise an outlook.
    assert analyze.outlook_scores(dict(list(amounts.items())[-200:])) == {}
