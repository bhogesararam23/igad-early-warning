from datetime import datetime, UTC

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.alerts.composer import compose_alert
from app.data.store import catalog_location, load_analysis, load_snapshot
from app.models.alert import Alert
from app.models.assessment import Assessment
from app.models.location import Location


ALERT_LEVELS = {"moderate", "high", "extreme"}


def explain(latest: dict, location: dict) -> str:
    if latest.get("spi3") is not None:
        drought = f"Drought is classified from SPI-3 ({latest['spi3']}) for the three months to {latest['drought_month']}."
    else:
        drought = "Drought is not classified because monthly rainfall is missing, out of date, or almost always zero."
    flood = f"Flood score {latest.get('flood_score')} is the highest local percentile rank of rainfall"
    if location.get("river_name") and latest.get("river_discharge_m3s") is not None:
        flood += (
            f" and {location['river_name']} discharge "
            f"({latest['river_discharge_m3s']} m³/s on {latest.get('river_discharge_date')})"
        )
    return f"{drought} {flood}."


def alert_as_of():
    """Snapshot date an alert belongs to, kept inside its stored context."""
    return Alert.raw_context["assessment"]["as_of"].as_string()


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
    """Make the database match the snapshot, keeping results from earlier dates."""
    snapshot = load_snapshot()
    existing = {
        (row.location_id, row.as_of): row for row in (await db.execute(select(Assessment))).scalars()
    }
    created: list[Assessment] = []
    for item in snapshot["locations"]:
        location = catalog_location(item["id"]) or item
        analysis = load_analysis(item["id"])
        latest = analysis["latest"]
        # A corrected archive can end earlier than before. Later results are withdrawn.
        await db.execute(
            delete(Assessment).where(Assessment.location_id == item["id"], Assessment.as_of > latest["as_of"])
        )
        await db.execute(delete(Alert).where(Alert.location_id == item["id"], alert_as_of() > latest["as_of"]))

        explanation = explain(latest, location)
        stored = existing.get((item["id"], latest["as_of"]))
        if stored:
            if stored.details == latest and stored.explanation == explanation:
                continue
            # Same date, different result: the method or the archive was corrected.
            await db.delete(stored)
            await db.execute(
                delete(Alert).where(Alert.location_id == item["id"], alert_as_of() == latest["as_of"])
            )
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
            explanation=explanation,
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


async def latest_assessments(db: AsyncSession) -> dict[str, Assessment]:
    """The most recent assessment of every site, read in one query."""
    newest = (
        select(Assessment.location_id, func.max(Assessment.as_of).label("as_of"))
        .group_by(Assessment.location_id)
        .subquery()
    )
    rows = await db.execute(
        select(Assessment)
        .join(newest, (Assessment.location_id == newest.c.location_id) & (Assessment.as_of == newest.c.as_of))
        .order_by(Assessment.id)
    )
    return {row.location_id: row for row in rows.scalars()}


async def latest_assessment(db: AsyncSession, location_id: str) -> Assessment | None:
    result = await db.execute(
        select(Assessment)
        .where(Assessment.location_id == location_id)
        .order_by(Assessment.as_of.desc(), Assessment.id.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()
