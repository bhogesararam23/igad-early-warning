from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class Location(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    country: str
    latitude: float
    longitude: float
    region: Optional[str] = None
    livelihood: Optional[str] = None
    river_name: Optional[str] = None
    created_at: datetime
