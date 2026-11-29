from fastapi import APIRouter

from app.api.v1.endpoints import analytics, devices, hotlists, sightings

api_router = APIRouter()
api_router.include_router(sightings.router, prefix="/sightings", tags=["sightings"])
api_router.include_router(hotlists.router, prefix="/hotlists", tags=["hotlists"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(devices.router, prefix="/devices", tags=["devices"])
