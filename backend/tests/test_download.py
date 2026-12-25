import importlib.util
import io
import json
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


daily = load("download_open_data")
monthly = load("download_monthly_data")
events = load("download_event_records")


@pytest.fixture
def archive(monkeypatch, tmp_path):
    (tmp_path / "locations.json").write_text(json.dumps({"locations": [{"id": "new"}, {"id": "kept"}]}))
    monkeypatch.setattr(daily, "CATALOG_PATH", tmp_path / "locations.json")
    monkeypatch.setattr(daily, "MANIFEST_PATH", tmp_path / "manifest.json")
    monkeypatch.setattr(daily, "CLIMATE_DIR", tmp_path / "climate")
    monkeypatch.setattr(daily, "DISCHARGE_DIR", tmp_path / "discharge")
    old = {"climate": {"source": daily.ERA5}, "discharge": None}
    daily.MANIFEST_PATH.write_text(json.dumps({"locations": {"kept": old}}))
    return tmp_path


def rain_rows(start, end, value):
    return [
        {"date": (start + timedelta(days=offset)).isoformat(), "precipitation_sum": value}
        for offset in range((end - start).days + 1)
    ]


def test_refresh_extends_a_file_and_replaces_only_recent_values(monkeypatch, archive):
    path = daily.CLIMATE_DIR / "kept.csv.gz"
    daily.write_csv_gz(path, ["date", *daily.CLIMATE_VARS], rain_rows(date(2026, 1, 1), date(2026, 6, 30), 1.0))
    requested = {}

    def provider(location, start, end):
        requested[location["id"]] = start
        return rain_rows(start, end, 2.0)

    monkeypatch.setattr(daily, "fetch_era5", provider)
    monkeypatch.setattr(daily, "fetch_power", provider)
    assert daily.update(date(2026, 7, 10)) == []

    assert requested == {"new": daily.CLIMATE_START, "kept": date(2026, 3, 2)}
    rows = {row["date"]: row["precipitation_sum"] for row in daily.read_csv_gz(path)}
    assert len(rows) == 191
    assert (rows["2026-03-01"], rows["2026-03-02"], rows["2026-07-10"]) == ("1.0", "2.0", "2.0")
    manifest = json.loads(daily.MANIFEST_PATH.read_text())["locations"]
    assert manifest["new"]["climate"]["source"] == daily.POWER
    assert manifest["kept"]["climate"] == {"source": daily.ERA5, "records": 191, "start": "2026-01-01", "end": "2026-07-10"}


def test_one_failing_provider_keeps_the_old_file_and_is_reported(monkeypatch, archive):
    path = daily.CLIMATE_DIR / "kept.csv.gz"
    daily.write_csv_gz(path, ["date", *daily.CLIMATE_VARS], rain_rows(date(2026, 1, 1), date(2026, 1, 9), 1.0))
    before = path.read_bytes()

    def broken(*_):
        raise RuntimeError("too many requests")

    monkeypatch.setattr(daily, "fetch_era5", broken)
    monkeypatch.setattr(daily, "fetch_power", lambda _, start, end: rain_rows(end, end, 2.0))
    assert daily.update(date(2026, 2, 1)) == ["kept"]
    assert path.read_bytes() == before
    manifest = json.loads(daily.MANIFEST_PATH.read_text())["locations"]
    assert manifest["kept"]["climate"] == {"source": daily.ERA5}
    assert manifest["new"]["climate"]["end"] == "2026-02-01"


def test_blank_values_never_replace_known_ones():
    old = [{"date": "2026-01-01", "rain": "5"}, {"date": "2026-01-02", "rain": "6"}]
    new = [{"date": "2026-01-02", "rain": None}, {"date": "2026-01-03", "rain": 7}, {"date": "2026-01-04", "rain": None}]
    merged = daily.merge_rows(old, new, "rain")
    assert [row["rain"] for row in merged] == ["5", "6", 7]


def test_only_missing_and_recent_months_are_fetched():
    table = {"%d-%02d" % month: {"a": "1.0"} for month in monthly.month_range(monthly.RAINFALL_START, (2026, 9))}
    table["2001-05"] = {"a": ""}
    assert monthly.months_to_fetch(table, ["a"], (2026, 11)) == [(2001, 5), (2026, 9), (2026, 10), (2026, 11)]
    assert monthly.last_finished_month(date(2026, 1, 3)) == (2025, 12)


def test_vegetation_is_weighted_by_pixels_and_skips_partial_months():
    header = "date,adm_level,PCODE,n_pixels,vim"
    rows = [f"2026-10-{day},2,X1,{pixels},{value}" for day in ("01", "11", "21") for pixels, value in ((3, 0.2), (1, 0.6))]
    rows += ["2026-11-01,2,X1,3,0.2", "2026-10-01,1,X1,3,0.9"]
    table = monthly.monthly_vegetation([header, *rows], {("2", "X1"): ["site"]})
    assert table == {"2026-10": {"site": "0.3000"}}


def test_reports_are_matched_to_whole_place_names():
    sites = [{"id": "ug-gulu", "name": "Gulu"}, {"id": "so-beledweyne", "name": "Beledweyne"}]
    assert events.named_sites("Floods in Bugulu and Belet Weyne", sites) == ["so-beledweyne"]
    assert events.named_sites("Gulu district", sites) == ["ug-gulu"]


def test_reports_of_the_same_flood_are_merged():
    floods = [
        ("a", date(2020, 5, 1), date(2020, 5, 10), "DFO"),
        ("a", date(2020, 5, 20), date(2020, 6, 3), "GLIDE"),
        ("a", date(2020, 9, 1), date(2020, 9, 2), "GLIDE"),
        ("b", date(2020, 5, 2), date(2020, 5, 3), "GLIDE"),
    ]
    assert events.merge_floods(floods) == [("a", date(2020, 5, 1), date(2020, 6, 3), "DFO+GLIDE"), *floods[2:]]


def test_validation_separates_real_signals_from_noise():
    sys.path.insert(0, str(SCRIPTS))
    validate = load("validate_levels")
    result = validate.compare([0.9, 0.8, 0.99], [0.1, 0.2, 0.3, 0.85], {"high": 0.8})
    assert result["levels"]["high"] == {"caught": 1.0, "ordinary": 0.25}
    assert result["separation"] == round(11 / 12, 2)
    assert validate.compare([1, 2, 3], [1, 2, 3], {})["separation"] == 0.5

    start = date(1994, 1, 1)
    scores = {start + timedelta(days=offset): 0.0 for offset in range(365 * 12)}
    scores[date(2000, 5, 3)] = 1.0
    floods = [{"location_id": "a", "start": "2000-05-05", "end": "2000-05-08"}]
    checked = validate.validate_floods({"a": scores}, floods)
    assert checked["events"] == 1
    assert checked["ordinary_periods"] == 10
    assert checked["separation"] == 1.0


def test_rivers_updated_before_a_failure_are_recorded(monkeypatch, archive):
    rivers = [{"id": key, "river_name": key, "river_latitude": 1, "river_longitude": 1} for key in ("kept", "new")]
    daily.CATALOG_PATH.write_text(json.dumps({"locations": rivers}))
    path = daily.DISCHARGE_DIR / "kept.csv.gz"
    daily.write_csv_gz(path, ["date", "river_discharge"], [{"date": "2026-06-01", "river_discharge": 1}])
    answers = [{"latitude": 1, "longitude": 1, "daily": {"time": ["2026-06-02"], "river_discharge": [2]}}]

    def fetch(*_):
        if not answers:
            raise RuntimeError("limit reached")
        return answers.pop()

    monkeypatch.setattr(daily, "fetch_json", fetch)
    monkeypatch.setattr(daily, "update_climate", lambda *_: {})
    assert daily.update(date(2026, 6, 2)) == ["rivers"]
    manifest = json.loads(daily.MANIFEST_PATH.read_text())["locations"]
    assert manifest["kept"]["discharge"]["end"] == "2026-06-02"
    assert manifest["new"]["discharge"] is None


def test_an_interrupted_write_keeps_the_old_file(archive):
    class Interrupted:
        def __str__(self):
            raise KeyboardInterrupt

    path = daily.CLIMATE_DIR / "kept.csv.gz"
    daily.write_csv_gz(path, ["date"], [{"date": "2026-01-01"}])
    with pytest.raises(KeyboardInterrupt):
        daily.write_csv_gz(path, ["date"], [{"date": Interrupted()}])
    assert daily.read_csv_gz(path) == [{"date": "2026-01-01"}]

    table = archive / "table.csv"
    monthly.write_table(table, {"2026-01": {"a": "1"}}, ["a"])
    with pytest.raises(KeyboardInterrupt):
        monthly.write_table(table, {"2026-01": {"a": Interrupted()}}, ["a"])
    assert monthly.read_table(table) == {"2026-01": {"a": "1"}}


def test_news_floods_need_more_than_one_report():
    day = date(2024, 5, 1)
    reports = [(day, day), (day + timedelta(days=5), day + timedelta(days=9)), (date(2024, 8, 1), date(2024, 8, 1))]
    assert events.cluster_reports(reports) == [(day, day + timedelta(days=9))]


def test_confirmed_warnings_are_compared_with_ordinary_weeks():
    sys.path.insert(0, str(SCRIPTS))
    validate = load("validate_levels")
    start = date(2000, 1, 1)
    days = {start + timedelta(days=offset): None for offset in range(366 * 6)}
    days[date(2002, 5, 4)] = "confirmed"
    days[date(2003, 5, 4)] = "not_confirmed"
    floods = [{"location_id": "a", "start": "2002-05-05"}]
    windows = validate.confirmation_windows({"a": days}, floods, range(2000, 2005))
    assert sorted(windows, key=str) == sorted(
        [("a", True, "confirmed"), ("a", False, "not_confirmed"), *[("a", False, None)] * 3], key=str
    )

    windows = [("a", True, "confirmed")] * 4 + [("a", True, None)] * 6 + [("a", False, "confirmed")] * 2
    windows += [("a", False, "not_confirmed")] * 5 + [("a", False, None)] * 13
    result = validate.validate_confirmation(windows)
    assert result["confirmed"] == {"caught": 0.4, "ordinary": 0.1, "ratio": 4.0, "ratio_range": [4.0, 4.0]}
    assert result["not_confirmed"]["ratio"] == 0


def test_area_rain_refresh_keeps_known_days_and_masks_missing_cells(monkeypatch, tmp_path):
    sys.path.insert(0, str(SCRIPTS))
    area = load("download_area_rain")
    monkeypatch.setattr(area, "AREA_RAIN_PATH", tmp_path / "area.csv.gz")
    monkeypatch.setattr(area, "FIRST_DAY", date(2026, 1, 1))
    known = {(date(2026, 1, 1) + timedelta(days=offset)).isoformat(): {"a": "1.00"} for offset in range(20)}
    del known["2026-01-03"]
    area.write_table(known, ["a"])
    assert area.read_table() == known
    wanted = area.days_to_fetch(known, ["a"], date(2026, 1, 21))
    assert wanted[0] == date(2026, 1, 3)
    assert wanted[1:] == [date(2026, 1, 8) + timedelta(days=offset) for offset in range(14)]

    np = area.np
    grid = np.full((40, 40), -999.0)
    transform = type("Grid", (), {"a": 0.1, "e": -0.1, "c": 30.0, "f": 4.0})
    site = {"longitude": 32.0, "latitude": 2.0}
    assert area.area_mean(grid, transform, site) == ""
    grid[20, 20], grid[0, 0] = 6.0, 500.0
    assert area.area_mean(grid, transform, site) == "6.00"


def test_a_repeat_run_only_asks_for_missing_sites(monkeypatch, archive):
    asked = []

    def provider(location, start, end):
        asked.append(location["id"])
        if location["id"] == "kept" and asked.count("kept") == 1:
            raise RuntimeError("limit reached")
        return rain_rows(end, end, 2.0)

    monkeypatch.setattr(daily, "fetch_era5", provider)
    monkeypatch.setattr(daily, "fetch_power", provider)
    assert daily.update(date(2026, 2, 1)) == ["kept"]
    assert daily.update(date(2026, 2, 1)) == []
    assert asked == ["new", "kept", "kept"]


def test_a_damaged_rain_file_does_not_stop_the_refresh(monkeypatch):
    sys.path.insert(0, str(SCRIPTS))
    area = load("download_area_rain")
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr("day.tif", b"A" * 1000)
    damaged = bytearray(content.getvalue())
    damaged[100] ^= 255
    for answer in (bytes(damaged), b"not a zip"):
        monkeypatch.setattr(area, "fetch", lambda _, answer=answer: answer)
        assert area.sample_day(date(2026, 8, 19), [{"id": "a"}]) == {"a": ""}


def forecast_module(monkeypatch, tmp_path):
    sys.path.insert(0, str(SCRIPTS))
    module = load("download_rain_forecast")
    monkeypatch.setattr(module, "CATALOG_PATH", tmp_path / "sites.json")
    monkeypatch.setattr(module, "AREA_RAIN_PATH", tmp_path / "area.csv.gz")
    monkeypatch.setattr(module, "FORECAST_PATH", tmp_path / "forecast.csv.gz")
    monkeypatch.setattr(module, "FIRST_RUN", date(2026, 1, 1))
    (tmp_path / "sites.json").write_text(json.dumps({"locations": [{"id": "a"}]}))
    return module


def test_forecast_refresh_keeps_fixed_runs_and_only_the_newest_other_run(monkeypatch, tmp_path):
    forecast = forecast_module(monkeypatch, tmp_path)
    class Today(date):
        @classmethod
        def today(cls):
            return cls(2026, 1, 15)

    monkeypatch.setattr(forecast, "date", Today)
    forecast.write_table({"2026-01-13": {"a": "1.00"}}, ["a"])
    forecast.FORECAST_PATH.rename(forecast.AREA_RAIN_PATH)
    forecast.write_table({"2026-01-01": {"a": "1.00"}, "2026-01-08": {"a": "2.00"}}, ["a"])

    asked = []

    def run(day, locations, masks):
        asked.append(day)
        return None if day == date(2026, 1, 14) else {"a": "3.00"}  # the newest run is late

    monkeypatch.setattr(forecast, "sample_run", run)
    forecast.main()
    assert asked == [date(2026, 1, 6), date(2026, 1, 11), date(2026, 1, 14), date(2026, 1, 13)]
    assert list(forecast.read_table(forecast.FORECAST_PATH)) == ["2026-01-01", "2026-01-06", "2026-01-11", "2026-01-13"]

    # When the measured rain stops, an old forecast is not reported as a success.
    monkeypatch.setattr(Today, "today", classmethod(lambda cls: cls(2026, 1, 25)))
    with pytest.raises(RuntimeError, match="too old"):
        forecast.main()


def test_forecast_index_gives_only_six_hour_rain(monkeypatch, tmp_path):
    forecast = forecast_module(monkeypatch, tmp_path)
    index = "\n".join(
        [
            "1:0:d=2026010100:APCP:surface:0-3 hour acc fcst:ENS",
            "2:100:d=2026010100:APCP:surface:0-6 hour acc fcst:ENS",
            "3:250:d=2026010100:TMP:surface:6 hour fcst:ENS",
            "4:300:d=2026010100:APCP:surface:18-24 hour acc fcst:ENS",
        ]
    )
    assert forecast.rain_messages(index) == {(0, 6): (100, 250), (18, 24): (300, None)}
    # A server that ignores the byte range sends the start of the file instead.
    monkeypatch.setattr(forecast, "fetch", lambda url, headers=None: index.encode() if url.endswith(".idx") else b"A" * 900)
    assert forecast.fetch_fields("file") == []
    # An incomplete run must not give a rain total that is too low.
    monkeypatch.setattr(forecast, "fetch", lambda url, headers=None: None)
    assert forecast.sample_run(date(2026, 1, 1), [{"id": "a"}], {}) is None


def test_outlook_check_compares_a_flood_with_the_same_run_in_other_years():
    validate = load("validate_levels")
    runs = [date(year, 6, 1) for year in range(2015, 2026)]
    yesterday = timedelta(days=1)
    outlook = {"s": {run: 0.99 if run.year == 2020 else 0.5 for run in runs}}
    current = {"s": {run - yesterday: 0.1 for run in runs}}
    raised = {"s": {date(2020, 6, 1)}}
    floods = [{"location_id": "s", "start": "2020-06-04"}]
    cases = validate.outlook_cases(outlook, current, raised, floods, range(2019, 2022))
    assert len(cases) == 1
    assert (cases[0]["outlook"], cases[0]["current"], cases[0]["caught"]) == (1.0, 0.5, True)
    assert cases[0]["ordinary"] == [False] * 10
    # A run on the day of the flood is not a forecast of it.
    assert validate.outlook_cases(outlook, current, raised, [{"location_id": "s", "start": "2020-06-01"}], range(2019, 2022)) == []
    result = validate.validate_outlook(cases)
    assert (result["gain"], result["raised"]) == (0.5, {"caught": 1.0, "ordinary": 0.0})
