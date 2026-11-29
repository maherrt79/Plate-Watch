from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps

router = APIRouter()


@router.get("/", response_model=List[schemas.Hotlist])
def read_hotlists(
    db: Session = Depends(deps.get_db),
    _: str = Depends(deps.verify_api_key),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> Any:
    """
    Retrieve hotlists.
    """
    return db.query(models.Hotlist).offset(skip).limit(limit).all()


@router.post("/", response_model=schemas.Hotlist, status_code=201)
def create_hotlist(
    *,
    db: Session = Depends(deps.get_db),
    hotlist_in: schemas.HotlistCreate,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Create new hotlist entry.
    """
    existing = (
        db.query(models.Hotlist)
        .filter(func.upper(models.Hotlist.plate_number) == hotlist_in.plate_number)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Plate already exists in hotlist")

    hotlist = models.Hotlist(
        plate_number=hotlist_in.plate_number,
        description=hotlist_in.description,
        category=hotlist_in.category,
    )
    db.add(hotlist)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Plate already exists in hotlist")
    db.refresh(hotlist)
    return hotlist


@router.delete("/{id}", response_model=schemas.Hotlist)
def delete_hotlist(
    *,
    db: Session = Depends(deps.get_db),
    id: UUID,
    _: str = Depends(deps.verify_api_key),
) -> Any:
    """
    Delete a hotlist entry.
    """
    hotlist = db.query(models.Hotlist).filter(models.Hotlist.id == id).first()
    if not hotlist:
        raise HTTPException(status_code=404, detail="Hotlist not found")
    db.delete(hotlist)
    db.commit()
    return hotlist
