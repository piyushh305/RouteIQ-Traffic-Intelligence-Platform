"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import health, incidents, predictions, routing, search, traffic, ws

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(search.router)
api_v1_router.include_router(routing.router)
api_v1_router.include_router(traffic.router)
api_v1_router.include_router(incidents.router)
api_v1_router.include_router(predictions.router)
api_v1_router.include_router(ws.router)
