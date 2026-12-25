import importlib.util
from datetime import date
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "refresh.py"
spec = importlib.util.spec_from_file_location("refresh_script", SCRIPT)
refresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresh)

MONDAY, TUESDAY = date(2026, 12, 21), date(2026, 12, 22)


@pytest.fixture
def calls(monkeypatch):
    """Records which scripts run. Names in calls.broken fail that many times."""

    class Calls(list):
        broken = {}

    calls = Calls()
    calls.broken = {}

    def run(script):
        calls.append(script)
        calls.broken[script] = calls.broken.get(script, 0) - 1
        return calls.broken[script] < 0

    monkeypatch.setattr(refresh, "run", run)
    monkeypatch.setattr(refresh, "PAUSE_SECONDS", 0)
    return calls


def test_measured_rain_comes_before_the_forecast_and_analysis_last(calls):
    assert refresh.refresh(TUESDAY) == (0, [])
    assert calls == [*refresh.DAILY, "analyze_climate.py"]
    assert calls.index("download_area_rain.py") < calls.index("download_rain_forecast.py")


def test_monthly_sources_run_once_a_week_or_on_request(calls):
    refresh.refresh(MONDAY)
    refresh.refresh(TUESDAY, everything=True)
    assert calls.count("download_monthly_data.py") == 2


def test_a_failed_source_is_retried_and_does_not_stop_the_others(calls):
    calls.broken = {"download_open_data.py": 1}
    assert refresh.refresh(TUESDAY) == (0, [])
    calls.clear()
    calls.broken = {"download_open_data.py": 9}
    assert refresh.refresh(TUESDAY) == (1, ["download_open_data.py"])
    assert calls[-2:] == ["download_rain_forecast.py", "analyze_climate.py"]


def test_nothing_is_publishable_when_the_analysis_fails(calls):
    calls.broken = {"analyze_climate.py": 1}
    assert refresh.refresh(TUESDAY)[0] == 2
