from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class Alert(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    location_id: str
    hazard_type: str
    risk_level: str
    generated_message: str
    raw_context: Any
    created_at: datetime
