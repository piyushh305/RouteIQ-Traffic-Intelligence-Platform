"""Health and readiness check endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_forecast_service, get_live_manager
from app.core.config import Settings
from app.ml.forecasting import CongestionForecastService
from app.traffic.polling import LiveTrafficManager

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(
    settings: Settings = Depends(get_app_settings),
    forecast_service: CongestionForecastService = Depends(get_forecast_service),
    live_manager: LiveTrafficManager = Depends(get_live_manager),
) -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "mode": settings.active_provider_mode,
        "is_demo_mode": settings.is_demo_mode,
        "mode_label": (
            "Demo Mode — Simulated Data"
            if settings.is_demo_mode
            else "Live Verified — TomTom Traffic"
        ),
        "ml_production_enabled": forecast_service.is_production_enabled,
        "active_ws_sessions": live_manager.active_connections,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
