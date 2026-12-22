from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class Assessment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: str
    as_of: str
    drought_level: str
    flood_level: str
    overall_level: str
    spi1: Optional[float] = None
    spi3: Optional[float] = None
    precipitation_mm: Optional[float] = None
    rain_3day_mm: Optional[float] = None
    rain_30day_mm: Optional[float] = None
    river_discharge_m3s: Optional[float] = None
    consecutive_dry_days: Optional[int] = None
    flood_score: Optional[float] = None
    explanation: str
    details: Any
    created_at: datetime
