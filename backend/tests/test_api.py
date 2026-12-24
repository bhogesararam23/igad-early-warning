from fastapi.testclient import TestClient

from app.main import app


def test_health_and_overview_are_offline():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["offline"] is True
        assert body["locations"] >= 30

        overview = client.get("/overview")
        assert overview.status_code == 200
        payload = overview.json()
        assert len(payload["locations"]) == body["locations"]
        first = payload["locations"][0]
        analysis = client.get(f"/locations/{first['id']}/analysis")
        assert analysis.status_code == 200
        assert "spi" in analysis.json()
        alerts = client.get("/alerts")
        assert alerts.status_code == 200
        checks = client.get("/validation").json()
        assert {"flood", "drought_vegetation", "drought_emergencies"} <= set(checks)
        countries = client.get("/geo/countries")
        assert countries.status_code == 200
        assert countries.json()["features"]


def test_restart_does_not_duplicate_assessments_or_alerts():
    with TestClient(app) as client:
        alerts_before = len(client.get("/alerts", params={"limit": 200}).json())

    with TestClient(app) as client:
        alerts_after = len(client.get("/alerts", params={"limit": 200}).json())
        assert alerts_after == alerts_before

    import asyncio

    from sqlalchemy import func, select

    from app.db.session import async_session_maker
    from app.models import Assessment

    async def count_assessments():
        async with async_session_maker() as session:
            return await session.scalar(select(func.count()).select_from(Assessment))

    with TestClient(app) as client:
        assert len(client.get("/locations").json()) == 34
    count = asyncio.run(count_assessments())
    assert count == 34


def test_missing_validation_file_is_a_clear_404(monkeypatch):
    from app.api import routes_overview

    def missing():
        raise FileNotFoundError

    monkeypatch.setattr(routes_overview, "load_validation", missing)
    with TestClient(app) as client:
        response = client.get("/validation")
    assert response.status_code == 404
    assert "validate_levels.py" in response.json()["detail"]
