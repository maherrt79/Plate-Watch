from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


# Shared properties
class DeviceBase(BaseModel):
    locationId: str = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9_-]+$",
        alias="location_id",
    )
    isActive: bool = Field(True, alias="is_active")

    model_config = ConfigDict(populate_by_name=True)


# Properties to receive on creation
class DeviceCreate(DeviceBase):
    pass


# Properties to receive on update
class DeviceUpdate(BaseModel):
    isActive: Optional[bool] = Field(None, alias="is_active")

    model_config = ConfigDict(populate_by_name=True)


# Properties to return to client
class Device(DeviceBase):
    id: UUID
    apiKeyId: str = Field(..., alias="api_key_id")
    lastSeen: Optional[datetime] = Field(None, alias="last_seen")
    createdAt: datetime = Field(..., alias="created_at")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class DeviceCreateResponse(Device):
    apiKey: str = Field(..., alias="api_key")
