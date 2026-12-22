from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.alert import Alert
from app.schemas.alert import Alert as AlertSchema

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=List[AlertSchema])
async def get_all_alerts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    hazard_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Alert).order_by(desc(Alert.created_at)).offset(skip).limit(limit)
    if hazard_type:
        query = query.where(Alert.hazard_type == hazard_type)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/locations/{location_id}/alerts", response_model=List[AlertSchema])
async def get_location_alerts(
    location_id: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Alert)
        .where(Alert.location_id == location_id)
        .order_by(desc(Alert.created_at))
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()
