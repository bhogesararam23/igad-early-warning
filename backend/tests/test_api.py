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
        countries = client.get("/geo/countries")
        assert countries.status_code == 200
        assert countries.json()["features"]
