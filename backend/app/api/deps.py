import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Generator, Optional
from uuid import UUID

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.core.config import settings
from app.core.security import decode_token
from app.db.session import SessionLocal


@dataclass
class AuthPrincipal:
    kind: str  # "user" | "device" | "mock"
    subject: str
    role: str  # "admin" | "operator" | "viewer" | "device"
    user: Optional[models.User] = None
    device: Optional[models.Device] = None


def get_db() -> Generator:
    try:
        db = SessionLocal()
        yield db
    finally:
        db.close()


def record_audit_event(
    db: Session,
    actor: str,
    action: str,
    target_type: str,
    target_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> None:
    """Persist an audit log entry inside the current database transaction."""
    entry = models.AuditLog(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=json.dumps(details, default=str) if details else None,
    )
    db.add(entry)


def authenticate_credentials(
    db: Session,
    authorization: Optional[str] = None,
    x_api_key: Optional[str] = None,
) -> AuthPrincipal:
    """
    Authenticate either a Bearer JWT user or an edge/dev x-api-key.

    Raises HTTPException(401) on missing or invalid credentials.
    """
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if not token:
            raise HTTPException(status_code=401, detail="Invalid bearer token")
        try:
            payload = decode_token(token, expected_type="access")
            user_id = UUID(str(payload.get("sub")))
        except ValueError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

        user = (
            db.query(models.User)
            .filter(models.User.id == user_id, models.User.is_active.is_(True))
            .first()
        )
        if not user:
            raise HTTPException(status_code=401, detail="User account inactive or not found")

        return AuthPrincipal(
            kind="user",
            subject=user.username,
            role=user.role,
            user=user,
        )

    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing authentication credentials")

    # Always check active provisioned Device SHA-256 keys (works in both dev & prod modes).
    key_hash = hashlib.sha256(x_api_key.encode("utf-8")).hexdigest()
    device = (
        db.query(models.Device)
        .filter(models.Device.api_key_hash == key_hash, models.Device.is_active.is_(True))
        .first()
    )
    if device:
        device.last_seen = datetime.now(timezone.utc)
        db.commit()
        return AuthPrincipal(
            kind="device",
            subject=device.location_id,
            role="device",
            device=device,
        )

    if (
        settings.USE_MOCK_AUTH
        and settings.MOCK_API_KEY
        and hmac.compare_digest(x_api_key, settings.MOCK_API_KEY)
    ):
        return AuthPrincipal(
            kind="mock",
            subject="dev-mock-admin",
            role="admin",
        )

    raise HTTPException(status_code=401, detail="Invalid API Key")


def get_current_principal(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_api_key: Optional[str] = Header(default=None, alias="x-api-key"),
    db: Session = Depends(get_db),
) -> AuthPrincipal:
    return authenticate_credentials(db=db, authorization=authorization, x_api_key=x_api_key)


def verify_api_key(
    principal: AuthPrincipal = Depends(get_current_principal),
) -> str:
    """Backward-compatible dependency returning the authenticated subject."""
    return principal.subject


def require_roles(*allowed_roles: str) -> Callable[..., AuthPrincipal]:
    """Enforce RBAC role membership for HTTP route handlers."""
    allowed_set = set(allowed_roles)

    def _dependency(principal: AuthPrincipal = Depends(get_current_principal)) -> AuthPrincipal:
        if principal.role not in allowed_set:
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient permissions for role '{principal.role}'",
            )
        return principal

    return _dependency
