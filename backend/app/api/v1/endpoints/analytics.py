from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps

router = APIRouter()


@router.get("/convoy", response_model=List[schemas.ConvoyGroup])
def get_convoy_analysis(
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator", "viewer", "device")),
    plate_number: str = Query(..., min_length=1, description="Target plate number to analyze"),
    time_window_seconds: int = Query(
        5, ge=1, le=300, description="Time window in seconds to consider as a convoy"
    ),
    start_date: Optional[datetime] = Query(None, description="Start date (ISO 8601)"),
    end_date: Optional[datetime] = Query(None, description="End date (ISO 8601)"),
    limit: int = Query(50, ge=1, le=200),
) -> Any:
    """
    Analyze sightings to find potential convoys for a specific plate.
    Returns a list of 'convoy groups' where the target plate was seen with other vehicles.
    """
    normalized_plate = plate_number.strip().upper()

    target_query = db.query(models.Sighting).filter(
        func.upper(models.Sighting.plate_number) == normalized_plate
    )
    if start_date:
        target_query = target_query.filter(models.Sighting.timestamp >= start_date)
    if end_date:
        target_query = target_query.filter(models.Sighting.timestamp <= end_date)

    target_sightings = (
        target_query.order_by(models.Sighting.timestamp.desc()).limit(limit).all()
    )
    if not target_sightings:
        return []

    window = timedelta(seconds=time_window_seconds)
    timestamps = [s.timestamp for s in target_sightings]
    min_ts = min(timestamps) - window
    max_ts = max(timestamps) + window
    location_ids = list({s.location_id for s in target_sightings})

    candidates = (
        db.query(models.Sighting)
        .filter(
            models.Sighting.location_id.in_(location_ids),
            models.Sighting.timestamp >= min_ts,
            models.Sighting.timestamp <= max_ts,
            func.upper(models.Sighting.plate_number) != normalized_plate,
        )
        .order_by(models.Sighting.timestamp.asc())
        .all()
    )

    candidates_by_location = defaultdict(list)
    for candidate in candidates:
        candidates_by_location[candidate.location_id].append(candidate)

    results = []
    for sighting in target_sightings:
        followers = [
            cand
            for cand in candidates_by_location.get(sighting.location_id, [])
            if abs((cand.timestamp - sighting.timestamp).total_seconds()) <= time_window_seconds
        ]
        if followers:
            results.append({"leader_sighting": sighting, "followers": followers})

    return results


@router.get("/od-matrix", response_model=List[schemas.ODMatrixEntry])
def get_od_matrix(
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin", "operator", "viewer", "device")),
    start_date: Optional[datetime] = Query(None, description="Start date (ISO 8601)"),
    end_date: Optional[datetime] = Query(None, description="End date (ISO 8601)"),
) -> Any:
    """
    Calculate Origin-Destination Matrix from consecutive cross-location sightings per plate.
    Returns a list of {origin, destination, count} objects.
    """
    subq_query = db.query(
        models.Sighting.location_id.label("destination"),
        func.lag(models.Sighting.location_id)
        .over(
            partition_by=models.Sighting.plate_number,
            order_by=models.Sighting.timestamp,
        )
        .label("origin"),
    )

    if start_date:
        subq_query = subq_query.filter(models.Sighting.timestamp >= start_date)
    if end_date:
        subq_query = subq_query.filter(models.Sighting.timestamp <= end_date)

    subq = subq_query.subquery()

    rows = (
        db.query(
            subq.c.origin,
            subq.c.destination,
            func.count().label("count"),
        )
        .filter(subq.c.origin.isnot(None), subq.c.origin != subq.c.destination)
        .group_by(subq.c.origin, subq.c.destination)
        .all()
    )

    return [
        {"origin": origin, "destination": destination, "count": count}
        for origin, destination, count in rows
    ]
