import hashlib
import hmac
from datetime import datetime, timezone
from typing import Generator, Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.core.config import settings
from app.db.session import SessionLocal


def get_db() -> Generator:
    try:
        db = SessionLocal()
        yield db
    finally:
        db.close()


def verify_api_key(
    x_api_key: Optional[str] = Header(default=None, alias="x-api-key"),
    db: Session = Depends(get_db),
) -> str:
    """
    Fail-closed API key authentication.
    In local dev mode (USE_MOCK_AUTH=True), verifies against MOCK_API_KEY.
    In production mode, verifies SHA-256 hash against active Device records.
    """
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API Key")

    if settings.USE_MOCK_AUTH:
        if not settings.MOCK_API_KEY or not hmac.compare_digest(x_api_key, settings.MOCK_API_KEY):
            raise HTTPException(status_code=401, detail="Invalid API Key")
        return x_api_key

    key_hash = hashlib.sha256(x_api_key.encode("utf-8")).hexdigest()
    device = (
        db.query(models.Device)
        .filter(models.Device.api_key_hash == key_hash, models.Device.is_active.is_(True))
        .first()
    )
    if not device:
        raise HTTPException(status_code=401, detail="Invalid API Key")

    device.last_seen = datetime.now(timezone.utc)
    db.commit()
    return x_api_key
