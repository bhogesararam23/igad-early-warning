from app.alerts.composer import compose_alert


def test_drought_alert_uses_local_numbers():
    message, context = compose_alert(
        "so-baidoa",
        "drought",
        {
            "drought_level": "high",
            "spi3": -1.42,
            "rain_30day_mm": 4.2,
            "consecutive_dry_days": 27,
        },
    )
    assert "Baidoa" in message
    assert "high drought" in message
    assert "-1.42" in message
    assert context["generator"] == "local-template"


def test_flood_alert_includes_river_when_present():
    message, context = compose_alert(
        "so-beledweyne",
        "flood",
        {
            "flood_level": "extreme",
            "precipitation_mm": 48.0,
            "rain_3day_mm": 91.5,
            "river_discharge_m3s": 820.0,
        },
    )
    assert "Beledweyne" in message
    assert "Shebelle" in message
    assert context["risk_level"] == "extreme"
