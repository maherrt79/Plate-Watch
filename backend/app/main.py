from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import models
from app.api import deps
from app.api.v1.api import api_router
from app.core.config import settings
from app.core.rate_limit import RateLimitMiddleware
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.base import Base
from app.services.alert_ws import alert_manager

logger = logging.getLogger(__name__)


def ensure_bootstrap_admin() -> None:
    """Seed an initial local admin user on startup when the users table is empty."""
    username = (settings.BOOTSTRAP_ADMIN_USERNAME or "").strip()
    password = settings.BOOTSTRAP_ADMIN_PASSWORD or ""
    if not username or not password:
        return

    db = SessionLocal()
    try:
        if db.query(models.User).count() == 0:
            admin_user = models.User(
                username=username,
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
            )
            db.add(admin_user)
            db.commit()
            logger.info("Seeded bootstrap local admin account '%s'", username)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)
    try:
        ensure_bootstrap_admin()
    except Exception as exc:
        logger.warning("Skipping bootstrap admin check during startup: %s", exc)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# Set all CORS enabled origins
if settings.BACKEND_CORS_ORIGINS:
    origins = [str(origin).rstrip("/") for origin in settings.BACKEND_CORS_ORIGINS]
else:
    origins = ["http://localhost:5173", "http://localhost:3000"]

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)


@app.get("/")
def root():
    return {"message": "Welcome to Plate-Watch API"}


@app.get("/health")
def health(db: Session = Depends(deps.get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}


@app.websocket("/ws/alerts")
async def websocket_alerts(
    websocket: WebSocket,
    db: Session = Depends(deps.get_db),
):
    """Authenticated WebSocket stream delivering real-time hotlist alert broadcasts."""
    token = websocket.query_params.get("token")
    api_key = websocket.query_params.get("api_key") or websocket.headers.get("x-api-key")
    auth_header = websocket.headers.get("authorization")
    if token and not auth_header:
        auth_header = f"Bearer {token}"

    try:
        principal = deps.authenticate_credentials(
            db=db,
            authorization=auth_header,
            x_api_key=api_key,
        )
    except HTTPException:
        await websocket.close(code=4401)
        return

    await alert_manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "subject": principal.subject,
                "role": principal.role,
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        alert_manager.disconnect(websocket)
    except Exception:
        alert_manager.disconnect(websocket)


app.include_router(api_router, prefix=settings.API_V1_STR)
