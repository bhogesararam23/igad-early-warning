import asyncio
import copy

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event

from app.data.store import load_analysis
from app.db.session import async_session_maker
from app.main import app
from app.models import Alert, Assessment
from app.services import assessment as service
from app.services.assessment import explain

SITE = "er-asmara"
# The tests must hold for any archive, so they start from fixed levels instead of the real ones.
CALM = {"drought_level": "low", "flood_level": "low", "overall_level": "low"}
AS_OF = load_analysis(SITE)["latest"]["as_of"]


async def forget_site():
    async with async_session_maker() as session:
        for model in (Alert, Assessment):
            await session.execute(delete(model).where(model.location_id == SITE))
        await session.commit()


@pytest.fixture
def archive(monkeypatch):
    """Lets a test change the latest values of one site, then restores the database."""
    changes = {}

    def patched(location_id):
        analysis = copy.deepcopy(load_analysis(location_id))
        if location_id == SITE:
            analysis["latest"].update({**CALM, **changes})
        return analysis

    monkeypatch.setattr(service, "load_analysis", patched)
    with TestClient(app):
        pass
    yield changes
    changes.clear()
    asyncio.run(forget_site())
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
    archive.update(as_of="2000-01-01", drought_level="extreme", overall_level="extreme", spi3=-2.0)
    assert [alert["risk_level"] for alert in site_alerts()] == ["extreme"]

    archive.clear()
    assert site_alerts() == []
    assert [alert["risk_level"] for alert in site_alerts(include_past=True)] == ["extreme"]
    with TestClient(app) as client:
        regional = client.get("/alerts", params={"limit": 200}).json()
    assert SITE not in {alert["location_id"] for alert in regional}


def test_result_is_withdrawn_when_the_archive_ends_earlier(archive):
    archive.update(as_of="2999-01-01", drought_level="extreme", overall_level="extreme", spi3=-2.0)
    assert site_level() == "extreme"

    archive.clear()
    assert site_level() == "low"
    assert site_alerts(include_past=True) == []


def test_explanation_never_shows_none():
    known = explain({"spi3": -0.4, "drought_month": "2026-11", "flood_score": 0.1}, {})
    assert "SPI-3 (-0.4) for the three months to 2026-11" in known
    missing = explain({"spi3": None, "drought_month": None, "flood_score": 0.0}, {})
    assert "not classified" in missing
    assert "None" not in known + missing


def test_corrected_vegetation_or_rain_values_replace_the_stored_ones(archive):
    archive.update(drought_level="high", overall_level="high", spi3=-1.2, vegetation_status="below")
    assert "supports this warning" in site_alerts()[0]["generated_message"]
    archive.update(vegetation_status="above")
    messages = [alert["generated_message"] for alert in site_alerts()]
    assert len(messages) == 1
    assert "above normal" in messages[0]


def test_overview_reads_only_the_newest_assessments(archive):
    archive.update(as_of="2000-01-01")
    site_level()
    archive.clear()
    site_level()

    loaded = []

    def count(row, _):
        loaded.append(row.as_of)

    async def newest():
        async with async_session_maker() as session:
            return (await service.latest_assessments(session))[SITE].as_of

    event.listen(Assessment, "load", count)
    try:
        assert asyncio.run(newest()) == AS_OF
    finally:
        event.remove(Assessment, "load", count)
    assert len(loaded) == 34
