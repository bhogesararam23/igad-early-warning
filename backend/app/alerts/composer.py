from app.data.store import catalog_location


DROUGHT_ACTIONS = {
    "moderate": "Watch pasture and water points closely and delay non-essential water use.",
    "high": "Protect remaining water, reduce herd pressure on weak pasture, and follow local drought advisories.",
    "extreme": "Move livestock toward reliable water if advised, conserve household water, and contact local disaster officers.",
}

FLOOD_ACTIONS = {
    "moderate": "Keep drains clear, avoid low riverbanks after heavy rain, and monitor local flood notices.",
    "high": "Move valuables and livestock away from flood-prone ground and avoid crossing swollen rivers.",
    "extreme": "Leave flood plains if water is rising, follow evacuation advice, and keep children away from moving water.",
}


VEGETATION_CLAUSES = {
    "below": "Vegetation in the area is also below normal, which supports this warning.",
    "normal": "Vegetation in the area is still close to normal.",
    "above": "Vegetation in the area is above normal, so check local conditions before acting.",
}


CONFIRMATION_CLAUSES = {
    "confirmed": "A second rain source also shows unusual rain in the area, which supports this warning.",
    "not_confirmed": "A second rain source does not show unusual rain in the area, so check local conditions before acting.",
    "river": "River flow sets this level, so rain data cannot confirm it.",
}


def compose_alert(location_id: str, hazard_type: str, assessment: dict) -> tuple[str, dict]:
    location = catalog_location(location_id) or {"name": location_id, "country": ""}
    name = location["name"]
    country = location["country"]
    if hazard_type == "drought":
        level = assessment["drought_level"]
        spi = assessment.get("spi3")
        action = DROUGHT_ACTIONS.get(level, "Continue monitoring rainfall and water availability.")
        vegetation = VEGETATION_CLAUSES.get(assessment.get("vegetation_status"))
        message = (
            f"{name}, {country} is under {level} drought stress. "
            f"The three months to {assessment['drought_month']} brought {assessment['rain_3month_mm']} mm of rain, "
            f"against {assessment['rain_3month_normal_mm']} mm in a normal year (SPI-3 {spi}). "
            f"{vegetation + ' ' if vegetation else ''}"
            f"{action}"
        )
    else:
        level = assessment["flood_level"]
        rain = assessment.get("precipitation_mm")
        rain_3day = assessment.get("rain_3day_mm")
        discharge = assessment.get("river_discharge_m3s")
        river = location.get("river_name")
        confirmation = CONFIRMATION_CLAUSES.get(assessment.get("flood_confirmation"))
        action = FLOOD_ACTIONS.get(level, "Stay alert to rainfall and river conditions.")
        river_clause = (
            f" The {river} discharge is {discharge} m³/s."
            if river and discharge is not None
            else ""
        )
        message = (
            f"{name}, {country} is under {level} flood watch. "
            f"Latest daily rainfall is {rain} mm and the 3-day total is {rain_3day} mm.{river_clause} "
            f"{confirmation + ' ' if confirmation else ''}"
            f"{action}"
        )
    context = {
        "location_id": location_id,
        "location_name": name,
        "country": country,
        "hazard_type": hazard_type,
        "risk_level": level,
        "assessment": assessment,
        "generator": "local-template",
    }
    return message, context
