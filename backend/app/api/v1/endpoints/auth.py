from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

router = APIRouter()


@router.post("/login", response_model=schemas.TokenResponse)
def login(
    *,
    db: Session = Depends(deps.get_db),
    credentials: schemas.LoginRequest,
) -> Any:
    """Authenticate a local user and issue JWT access and refresh tokens."""
    username = credentials.username.strip()
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive")

    deps.record_audit_event(
        db,
        actor=user.username,
        action="auth.login",
        target_type="user",
        target_id=str(user.id),
        details={"role": user.role},
    )
    db.commit()

    return {
        "access_token": create_access_token(str(user.id), user.username, user.role),
        "refresh_token": create_refresh_token(str(user.id), user.username, user.role),
        "token_type": "bearer",
        "user": user,
    }


@router.post("/refresh", response_model=schemas.TokenResponse)
def refresh_tokens(
    *,
    db: Session = Depends(deps.get_db),
    payload: schemas.RefreshRequest,
) -> Any:
    """Exchange a valid refresh token for a fresh access/refresh token pair."""
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = UUID(str(decoded.get("sub")))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from exc

    user = (
        db.query(models.User)
        .filter(models.User.id == user_id, models.User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=401, detail="User account inactive or not found")

    return {
        "access_token": create_access_token(str(user.id), user.username, user.role),
        "refresh_token": create_refresh_token(str(user.id), user.username, user.role),
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me", response_model=schemas.UserOut)
def read_current_user(
    principal: deps.AuthPrincipal = Depends(deps.get_current_principal),
) -> Any:
    """Return the authenticated JWT user's profile."""
    if not principal.user:
        raise HTTPException(
            status_code=401,
            detail="Bearer user token required for /auth/me",
        )
    return principal.user


@router.get("/users", response_model=List[schemas.UserOut])
def list_users(
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin")),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
) -> Any:
    """List local user accounts (admin only)."""
    return db.query(models.User).order_by(models.User.created_at.asc()).offset(skip).limit(limit).all()


@router.post("/users", response_model=schemas.UserOut, status_code=201)
def create_user(
    *,
    db: Session = Depends(deps.get_db),
    user_in: schemas.UserCreate,
    principal: deps.AuthPrincipal = Depends(deps.require_roles("admin")),
) -> Any:
    """Create a new local user with assigned RBAC role (admin only)."""
    existing = db.query(models.User).filter(models.User.username == user_in.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = models.User(
        username=user_in.username,
        email=user_in.email.strip() if user_in.email else None,
        password_hash=hash_password(user_in.password),
        role=user_in.role,
        is_active=user_in.is_active,
    )
    db.add(user)
    try:
        db.flush()
        deps.record_audit_event(
            db,
            actor=principal.subject,
            action="user.create",
            target_type="user",
            target_id=str(user.id),
            details={"username": user.username, "role": user.role},
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Username or email already exists")
    db.refresh(user)
    return user


@router.get("/audit-logs", response_model=List[schemas.AuditLogOut])
def list_audit_logs(
    db: Session = Depends(deps.get_db),
    _: deps.AuthPrincipal = Depends(deps.require_roles("admin")),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> Any:
    """List security audit events (admin only)."""
    return (
        db.query(models.AuditLog)
        .order_by(models.AuditLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
