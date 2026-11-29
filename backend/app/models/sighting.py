import uuid
from sqlalchemy import Boolean, Column, DateTime, Index, String, func
from sqlalchemy.dialects.postgresql import UUID

from app.models.base import Base


class Sighting(Base):
    __table_args__ = (
        Index("ix_sightings_plate_timestamp", "plate_number", "timestamp"),
        Index("ix_sightings_location_timestamp", "location_id", "timestamp"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plate_number = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    location_id = Column(String(100), nullable=False, index=True)
    is_hot = Column(Boolean, default=False, index=True)
    hotlist_category = Column(String, nullable=True)
    vehicle_make = Column(String, nullable=True)
    vehicle_model = Column(String, nullable=True)
    vehicle_color = Column(String, nullable=True)
    direction = Column(String, nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged_by = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
