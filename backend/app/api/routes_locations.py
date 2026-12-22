from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.store import load_analysis
from app.db.session import get_db
from app.models.location import Location
from app.schemas.location import Location as LocationSchema
from app.services.assessment import latest_assessment

router = APIRouter(prefix="/locations", tags=["locations"])


@router.get("", response_model=List[LocationSchema])
async def list_locations(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Location).order_by(Location.country, Location.name))
    return result.scalars().all()


@router.get("/{location_id}", response_model=LocationSchema)
async def get_location(location_id: str, db: AsyncSession = Depends(get_db)):
    location = await db.get(Location, location_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    return location


@router.get("/{location_id}/analysis")
async def get_location_analysis(location_id: str, db: AsyncSession = Depends(get_db)):
    location = await db.get(Location, location_id)
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    try:
        analysis = load_analysis(location_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    assessment = await latest_assessment(db, location_id)
    return {
        "location": LocationSchema.model_validate(location),
        "latest": analysis["latest"],
        "climatology": analysis["climatology"],
        "monthly": analysis["monthly"][-36:],
        "spi": analysis["spi"][-36:],
        "daily_recent": analysis["daily_recent"],
        "assessment": assessment,
    }
