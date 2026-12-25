from app.alerts.composer import compose_alert


def test_drought_alert_uses_local_numbers():
    message, context = compose_alert(
        "so-baidoa",
        "drought",
        {
            "drought_level": "high",
            "spi3": -1.42,
            "drought_month": "2026-11",
            "rain_3month_mm": 41.5,
            "rain_3month_normal_mm": 160.2,
            "vegetation_status": "no_data",
        },
    )
    assert "Baidoa" in message
    assert "high drought" in message
    assert "-1.42" in message
    assert "41.5 mm of rain, against 160.2 mm" in message
    assert "Vegetation" not in message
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


def test_flood_alert_says_whether_a_second_source_agrees():
    def text(confirmation):
        assessment = {
            "flood_level": "high",
            "precipitation_mm": 48.0,
            "rain_3day_mm": 91.5,
            "flood_confirmation": confirmation,
        }
        return compose_alert("ke-nairobi", "flood", assessment)[0]

    assert "supports this warning" in text("confirmed")
    assert "check local conditions" in text("not_confirmed")
    assert "River flow sets this level" in text("river")
    assert "second rain source" not in text("no_data")
