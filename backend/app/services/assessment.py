from datetime import datetime, UTC

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.alerts.composer import compose_alert
from app.data.store import catalog_location, load_analysis, load_snapshot
from app.models.alert import Alert
from app.models.assessment import Assessment
from app.models.location import Location


ALERT_LEVELS = {"moderate", "high", "extreme"}


def explain(latest: dict, location: dict) -> str:
    parts = [
        f"Drought is classified from SPI-3 ({latest.get('spi3')}).",
        f"Flood score {latest.get('flood_score')} uses local rainfall percentiles",
    ]
    if location.get("river_name") and latest.get("river_discharge_m3s") is not None:
        parts.append(f"and {location['river_name']} discharge of {latest['river_discharge_m3s']} m³/s")
    return " ".join(parts) + "."


async def seed_locations(db: AsyncSession) -> None:
    snapshot = load_snapshot()
    for item in snapshot["locations"]:
        existing = await db.get(Location, item["id"])
        if existing:
            continue
        db.add(
            Location(
                id=item["id"],
                name=item["name"],
                country=item["country"],
                latitude=item["latitude"],
                longitude=item["longitude"],
                region=item.get("region"),
                livelihood=item.get("livelihood"),
                river_name=item.get("river_name"),
            )
        )
    await db.commit()


async def persist_assessments(db: AsyncSession) -> list[Assessment]:
    snapshot = load_snapshot()
    existing = set(
        (await db.execute(select(Assessment.location_id, Assessment.as_of))).all()
    )
    created: list[Assessment] = []
    for item in snapshot["locations"]:
        location = catalog_location(item["id"]) or item
        analysis = load_analysis(item["id"])
        latest = analysis["latest"]
        if (item["id"], latest["as_of"]) in existing:
            continue
        assessment = Assessment(
            location_id=item["id"],
            as_of=latest["as_of"],
            drought_level=latest["drought_level"],
            flood_level=latest["flood_level"],
            overall_level=latest["overall_level"],
            spi1=latest.get("spi1"),
            spi3=latest.get("spi3"),
            precipitation_mm=latest.get("precipitation_mm"),
            rain_3day_mm=latest.get("rain_3day_mm"),
            rain_30day_mm=latest.get("rain_30day_mm"),
            river_discharge_m3s=latest.get("river_discharge_m3s"),
            consecutive_dry_days=latest.get("consecutive_dry_days"),
            flood_score=latest.get("flood_score"),
            explanation=explain(latest, location),
            details=latest,
        )
        db.add(assessment)
        created.append(assessment)

        for hazard_type, level in (("drought", latest["drought_level"]), ("flood", latest["flood_level"])):
            if level not in ALERT_LEVELS:
                continue
            message, context = compose_alert(item["id"], hazard_type, latest)
            db.add(
                Alert(
                    location_id=item["id"],
                    hazard_type=hazard_type,
                    risk_level=level,
                    generated_message=message,
                    raw_context=context,
                    created_at=datetime.now(UTC),
                )
            )
    await db.commit()
    return created


async def latest_assessment(db: AsyncSession, location_id: str) -> Assessment | None:
    result = await db.execute(
        select(Assessment)
        .where(Assessment.location_id == location_id)
        .order_by(Assessment.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()
