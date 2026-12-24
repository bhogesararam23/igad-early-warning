from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.alert import Alert
from app.models.assessment import Assessment
from app.schemas.alert import Alert as AlertSchema
from app.services.assessment import alert_as_of

router = APIRouter(tags=["alerts"])


def alert_query(include_past: bool):
    """Newest alerts first; by default only those of each site's latest assessment."""
    query = select(Alert).order_by(desc(Alert.created_at), desc(Alert.id))
    if include_past:
        return query
    latest = (
        select(func.max(Assessment.as_of))
        .where(Assessment.location_id == Alert.location_id)
        .correlate(Alert)
        .scalar_subquery()
    )
    return query.where(alert_as_of() == latest)


@router.get("/alerts", response_model=List[AlertSchema])
async def get_all_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    hazard_type: Optional[str] = None,
    include_past: bool = False,
    db: AsyncSession = Depends(get_db),
):
    query = alert_query(include_past).offset(skip).limit(limit)
    if hazard_type:
        query = query.where(Alert.hazard_type == hazard_type)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/locations/{location_id}/alerts", response_model=List[AlertSchema])
async def get_location_alerts(
    location_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    include_past: bool = False,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        alert_query(include_past)
        .where(Alert.location_id == location_id)
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()
