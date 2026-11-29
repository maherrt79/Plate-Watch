from datetime import datetime
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


RoleType = Literal["admin", "operator", "viewer"]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    email: Optional[str] = Field(None, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleType = "viewer"
    is_active: bool = True

    @field_validator("username")
    @classmethod
    def clean_username(cls, v: str) -> str:
        return v.strip()


class UserOut(BaseModel):
    id: UUID
    username: str
    email: Optional[str] = None
    role: RoleType
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class AuditLogOut(BaseModel):
    id: UUID
    actor: str
    action: str
    target_type: str
    target_id: Optional[str] = None
    details: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AlertEvent(BaseModel):
    type: Literal["alert", "alert_ack"] = "alert"
    sighting_id: UUID
    plate_number: str
    location_id: str
    category: Optional[str] = None
    severity: Literal["critical", "warning", "info"] = "info"
    timestamp: datetime
    acknowledged_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
