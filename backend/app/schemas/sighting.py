from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


# Shared properties
class SightingBase(BaseModel):
    plateNumber: str = Field(..., min_length=1, max_length=20, alias="plate_number")
    timestamp: datetime
    locationId: str = Field(..., min_length=1, max_length=100, alias="location_id")
    vehicleMake: Optional[str] = Field(None, alias="vehicle_make")
    vehicleModel: Optional[str] = Field(None, alias="vehicle_model")
    vehicleColor: Optional[str] = Field(None, alias="vehicle_color")
    direction: Optional[str] = None

    @field_validator("plateNumber")
    @classmethod
    def normalize_plate(cls, v: str) -> str:
        normalized = v.strip().upper()
        if not normalized:
            raise ValueError("Plate number must not be empty")
        return normalized

    model_config = ConfigDict(populate_by_name=True)


# Properties to receive on creation
class SightingCreate(SightingBase):
    pass


# Properties to return to client
class Sighting(SightingBase):
    id: UUID
    createdAt: datetime = Field(..., alias="created_at")
    isHot: bool = Field(False, alias="is_hot")
    hotlistCategory: Optional[str] = Field(None, alias="hotlist_category")
    acknowledgedAt: Optional[datetime] = Field(None, alias="acknowledged_at")
    acknowledgedBy: Optional[str] = Field(None, alias="acknowledged_by")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class SightingStats(BaseModel):
    total_sightings: int
    total_alerts: int
    alerts_by_category: dict[str, int]
