from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, field_validator


class HotlistBase(BaseModel):
    plate_number: str
    description: Optional[str] = None
    category: Optional[str] = "info"

    @field_validator("plate_number")
    @classmethod
    def normalize_plate(cls, v: str) -> str:
        normalized = v.strip().upper()
        if not normalized:
            raise ValueError("Plate number must not be empty")
        return normalized

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: Optional[str]) -> str:
        if not v or not v.strip():
            return "info"
        return v.strip().lower()


class HotlistCreate(HotlistBase):
    pass


class Hotlist(HotlistBase):
    id: UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
