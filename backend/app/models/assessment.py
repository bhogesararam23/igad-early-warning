from datetime import datetime, UTC
from typing import Any, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from .base import Base


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_id: Mapped[str] = mapped_column(ForeignKey("locations.id"), nullable=False, index=True)
    as_of: Mapped[str] = mapped_column(String, nullable=False)
    drought_level: Mapped[str] = mapped_column(String, nullable=False)
    flood_level: Mapped[str] = mapped_column(String, nullable=False)
    overall_level: Mapped[str] = mapped_column(String, nullable=False)
    spi1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    spi3: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precipitation_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rain_3day_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rain_30day_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    river_discharge_m3s: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    consecutive_dry_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    flood_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[Any] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    location: Mapped["Location"] = relationship("Location", back_populates="assessments")
