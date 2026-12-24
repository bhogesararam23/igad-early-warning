import copy

import pytest
from fastapi.testclient import TestClient

from app.data.store import load_analysis
from app.main import app
from app.services import assessment as service
from app.services.assessment import explain

SITE = "dj-djibouti"


@pytest.fixture
def archive(monkeypatch):
    """Lets a test change the latest values of one site, then restores the database."""
    changes = {}

    def patched(location_id):
        analysis = copy.deepcopy(load_analysis(location_id))
        if location_id == SITE:
            analysis["latest"].update(changes)
        return analysis

    with TestClient(app):
        pass
    monkeypatch.setattr(service, "load_analysis", patched)
    yield changes
    changes.clear()
    with TestClient(app):
        pass


def site_alerts(**params):
    with TestClient(app) as client:
        return client.get(f"/locations/{SITE}/alerts", params=params).json()


def site_level():
    with TestClient(app) as client:
        cards = client.get("/overview").json()["locations"]
    return next(card["overall_level"] for card in cards if card["id"] == SITE)


def test_corrected_result_for_the_same_date_replaces_the_stored_one(archive):
    assert site_alerts() == []
    archive.update(drought_level="high", overall_level="high", spi3=-1.2)
    assert [alert["risk_level"] for alert in site_alerts()] == ["high"]
    assert site_level() == "high"

    archive.clear()
    assert site_alerts(include_past=True) == []
    assert site_level() == "low"


def test_past_alerts_are_hidden_after_a_newer_snapshot(archive):
    # Dates before the real snapshot, so restoring the archive leaves it as the latest.
    archive.update(as_of="2026-12-01", drought_level="extreme", overall_level="extreme", spi3=-2.0)
    with TestClient(app) as client:
        everything = client.get(f"/locations/{SITE}/alerts", params={"include_past": True}).json()
        current = client.get(f"/locations/{SITE}/alerts").json()
        regional = client.get("/alerts", params={"limit": 200}).json()
    assert [alert["risk_level"] for alert in everything] == ["extreme"]
    assert current == []
    assert SITE not in {alert["location_id"] for alert in regional}


def test_explanation_never_shows_none():
    latest = {"spi3": None, "spi1": -0.4, "flood_score": 0.1}
    assert "SPI-1 (-0.4)" in explain(latest, {})
    assert "None" not in explain(latest, {})
    assert "None" not in explain({"spi3": None, "spi1": None, "flood_score": 0.0}, {})
