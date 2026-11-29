import logging
from datetime import datetime
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/stats", response_model=schemas.SightingStats)
def get_stats(
    db: Session = Depends(deps.get_db),
    _: str = Depends(deps.verify_api_key),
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
    sighting_in: schemas.SightingCreate,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Create new sighting.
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
    return sighting


@router.get("/", response_model=List[schemas.Sighting])
def read_sightings(
    response: Response,
    db: Session = Depends(deps.get_db),
    _: str = Depends(deps.verify_api_key),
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
