import hashlib
import secrets
from datetime import datetime, timezone
from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps

router = APIRouter()


@router.get("/", response_model=List[schemas.Device])
def read_devices(
    db: Session = Depends(deps.get_db),
    _: str = Depends(deps.verify_api_key),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> Any:
    """
    List registered edge devices.
    """
    return db.query(models.Device).offset(skip).limit(limit).all()


@router.post("/", response_model=schemas.DeviceCreateResponse, status_code=201)
def create_device(
    *,
    db: Session = Depends(deps.get_db),
    device_in: schemas.DeviceCreate,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Register a new edge device and issue a one-time API key.
    """
    existing = (
        db.query(models.Device)
        .filter(models.Device.location_id == device_in.locationId)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Device location_id already exists")

    raw_key = f"pw_{secrets.token_urlsafe(32)}"
    api_key_id = f"key_{secrets.token_hex(6)}"
    api_key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    device = models.Device(
        location_id=device_in.locationId,
        api_key_id=api_key_id,
        api_key_hash=api_key_hash,
        is_active=device_in.isActive,
    )
    db.add(device)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Device location_id already exists")
    db.refresh(device)

    return {
        "id": device.id,
        "location_id": device.location_id,
        "is_active": device.is_active,
        "api_key_id": device.api_key_id,
        "last_seen": device.last_seen,
        "created_at": device.created_at,
        "api_key": raw_key,
    }


@router.patch("/{id}", response_model=schemas.Device)
def update_device(
    *,
    db: Session = Depends(deps.get_db),
    id: UUID,
    device_in: schemas.DeviceUpdate,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Update device status (e.g., activate/deactivate).
    """
    device = db.query(models.Device).filter(models.Device.id == id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    if device_in.isActive is not None:
        device.is_active = device_in.isActive

    db.commit()
    db.refresh(device)
    return device


@router.post("/{id}/heartbeat", response_model=schemas.Device)
def device_heartbeat(
    *,
    db: Session = Depends(deps.get_db),
    id: UUID,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Record an edge device heartbeat.
    """
    device = db.query(models.Device).filter(models.Device.id == id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")

    device.last_seen = datetime.now(timezone.utc)
    db.commit()
    db.refresh(device)
    return device


@router.delete("/{id}", response_model=schemas.Device)
def delete_device(
    *,
    db: Session = Depends(deps.get_db),
    id: UUID,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Delete a registered device.
    """
    device = db.query(models.Device).filter(models.Device.id == id).first()
    if not device:
        raise HTTPException(status_code=404, detail="Device not found")
    db.delete(device)
    db.commit()
    return device
