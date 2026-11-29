import logging
from datetime import datetime, timezone
from typing import Any, List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.services.alert_ws import alert_manager, map_category_to_severity

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/stats", response_model=schemas.SightingStats)
def get_stats(
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator", "viewer", "device")),
) -> Any:
    """
    Get sighting statistics.
    """
    total = db.query(models.Sighting).count()
    alerts = db.query(models.Sighting).filter(models.Sighting.is_hot.is_(True)).count()

    rows = (
        db.query(models.Sighting.hotlist_category, func.count(models.Sighting.id))
        .filter(models.Sighting.is_hot.is_(True))
        .group_by(models.Sighting.hotlist_category)
        .all()
    )

    category_counts = {row[0]: row[1] for row in rows if row[0]}

    return {
        "total_sightings": total,
        "total_alerts": alerts,
        "alerts_by_category": category_counts,
    }


@router.post("/", response_model=schemas.Sighting, status_code=201)
def create_sighting(
    *,
    db: Session = Depends(deps.get_db),
    background_tasks: BackgroundTasks,
    sighting_in: schemas.SightingCreate,
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator", "device")),
) -> Any:
    """
    Create new sighting and broadcast hotlist matches over /ws/alerts.
    """
    is_hot = False
    hotlist_category = None
    hotlist_entry = (
        db.query(models.Hotlist)
        .filter(func.upper(models.Hotlist.plate_number) == sighting_in.plateNumber)
        .first()
    )
    if hotlist_entry:
        is_hot = True
        hotlist_category = hotlist_entry.category
        logger.warning(
            "Hotlist match for plate %s (%s)",
            sighting_in.plateNumber,
            hotlist_entry.category,
        )

    sighting = models.Sighting(
        plate_number=sighting_in.plateNumber,
        timestamp=sighting_in.timestamp,
        location_id=sighting_in.locationId,
        is_hot=is_hot,
        hotlist_category=hotlist_category,
        vehicle_make=sighting_in.vehicleMake,
        vehicle_model=sighting_in.vehicleModel,
        vehicle_color=sighting_in.vehicleColor,
        direction=sighting_in.direction,
    )
    db.add(sighting)
    db.commit()
    db.refresh(sighting)

    if is_hot:
        background_tasks.add_task(
            alert_manager.broadcast_json,
            {
                "type": "alert",
                "sighting_id": str(sighting.id),
                "plate_number": sighting.plate_number,
                "location_id": sighting.location_id,
                "category": sighting.hotlist_category,
                "severity": map_category_to_severity(sighting.hotlist_category),
                "timestamp": sighting.timestamp.isoformat(),
                "acknowledged_at": None,
                "acknowledged_by": None,
            },
        )

    return sighting


@router.post("/{id}/ack", response_model=schemas.Sighting)
def acknowledge_sighting_alert(
    *,
    db: Session = Depends(deps.get_db),
    background_tasks: BackgroundTasks,
    id: UUID,
    principal: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator")),
) -> Any:
    """
    Acknowledge a hotlist sighting alert and notify connected WebSocket clients.
    """
    sighting = db.query(models.Sighting).filter(models.Sighting.id == id).first()
    if not sighting:
        raise HTTPException(status_code=404, detail="Sighting not found")

    if sighting.acknowledged_at is None:
        sighting.acknowledged_at = datetime.now(timezone.utc)
        sighting.acknowledged_by = principal.subject
        deps.record_audit_event(
            db,
            actor=principal.subject,
            action="alert.ack",
            target_type="sighting",
            target_id=str(sighting.id),
            details={"plate_number": sighting.plate_number, "location_id": sighting.location_id},
        )
        db.commit()
        db.refresh(sighting)

    background_tasks.add_task(
        alert_manager.broadcast_json,
        {
            "type": "alert_ack",
            "sighting_id": str(sighting.id),
            "plate_number": sighting.plate_number,
            "location_id": sighting.location_id,
            "category": sighting.hotlist_category,
            "severity": map_category_to_severity(sighting.hotlist_category),
            "timestamp": sighting.timestamp.isoformat(),
            "acknowledged_at": sighting.acknowledged_at.isoformat() if sighting.acknowledged_at else None,
            "acknowledged_by": sighting.acknowledged_by,
        },
    )
    return sighting


@router.get("/", response_model=List[schemas.Sighting])
def read_sightings(
    response: Response,
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator", "viewer", "device")),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    plateNumber: Optional[str] = None,
    locationId: Optional[str] = None,
    startDate: Optional[datetime] = None,
    endDate: Optional[datetime] = None,
    hotlistCategory: Optional[str] = None,
) -> Any:
    """
    Retrieve sightings.
    """
    query = db.query(models.Sighting)

    if plateNumber:
        query = query.filter(models.Sighting.plate_number.ilike(f"%{plateNumber}%"))

    if locationId:
        query = query.filter(models.Sighting.location_id == locationId)

    if startDate:
        query = query.filter(models.Sighting.timestamp >= startDate)

    if endDate:
        query = query.filter(models.Sighting.timestamp <= endDate)

    if hotlistCategory:
        if hotlistCategory == "All Alerts":
            query = query.filter(models.Sighting.is_hot.is_(True))
        elif hotlistCategory != "All":
            query = query.filter(models.Sighting.hotlist_category == hotlistCategory)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    sightings = (
        query.order_by(models.Sighting.timestamp.desc()).offset(skip).limit(limit).all()
    )
    return sightings
