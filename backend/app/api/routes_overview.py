from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.store import load_geojson, load_snapshot, load_sources
from app.db.session import get_db
from app.models.assessment import Assessment
from app.models.location import Location

router = APIRouter(tags=["overview"])


@router.get("/overview")
async def get_overview(db: AsyncSession = Depends(get_db)):
    snapshot = load_snapshot()
    locations = (await db.execute(select(Location))).scalars().all()
    latest_by_id = {}
    for location in locations:
        result = await db.execute(
            select(Assessment)
            .where(Assessment.location_id == location.id)
            .order_by(Assessment.created_at.desc())
            .limit(1)
        )
        assessment = result.scalar_one_or_none()
        latest_by_id[location.id] = assessment

    counts = {"low": 0, "moderate": 0, "high": 0, "extreme": 0, "unknown": 0}
    cards = []
    for item in snapshot["locations"]:
        assessment = latest_by_id.get(item["id"])
        level = assessment.overall_level if assessment else item.get("overall_level", "unknown")
        counts[level] = counts.get(level, 0) + 1
        cards.append(
            {
                **item,
                "drought_level": assessment.drought_level if assessment else item.get("drought_level"),
                "flood_level": assessment.flood_level if assessment else item.get("flood_level"),
                "overall_level": level,
                "explanation": assessment.explanation if assessment else None,
            }
        )
    return {
        "generated_on": snapshot["generated_on"],
        "method": snapshot["method"],
        "counts": counts,
        "locations": cards,
    }


@router.get("/geo/countries")
async def get_countries():
    return load_geojson()


@router.get("/sources")
async def get_sources():
    return load_sources()


@router.get("/health")
async def health():
    snapshot = load_snapshot()
    return {
        "status": "ok",
        "offline": True,
        "locations": len(snapshot["locations"]),
        "as_of": snapshot["locations"][0]["as_of"] if snapshot["locations"] else None,
    }
