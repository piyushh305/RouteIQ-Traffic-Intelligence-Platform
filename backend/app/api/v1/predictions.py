"""ML congestion forecasting and system/API observability metrics endpoints."""

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_app_settings, get_forecast_service, get_live_manager
from app.core.config import Settings
from app.core.logging import metrics_collector
from app.ml.forecasting import CongestionForecastService
from app.schemas.ml import CongestionForecastResponse
from app.traffic.polling import LiveTrafficManager

router = APIRouter(tags=["Predictions & Metrics"])


@router.get("/predictions", response_model=CongestionForecastResponse)
async def get_congestion_predictions(
    segment_id: str = Query(default="corridor-frc0"),
    road_name: str = Query(default="Primary Corridor"),
    current_speed_kmh: float = Query(default=48.0, ge=0.0, le=180.0),
    free_flow_speed_kmh: float = Query(default=85.0, gt=5.0, le=180.0),
    nearby_incidents: int = Query(default=0, ge=0, le=20),
    weather_severity: float = Query(default=0.0, ge=0.0, le=1.0),
    forecast_service: CongestionForecastService = Depends(get_forecast_service),
) -> CongestionForecastResponse:
    return forecast_service.predict(
        segment_id=segment_id,
        road_name=road_name,
        current_speed_kmh=current_speed_kmh,
        free_flow_speed_kmh=free_flow_speed_kmh,
        nearby_incidents=nearby_incidents,
        weather_severity=weather_severity,
    )


@router.get("/metrics")
async def get_system_metrics(
    settings: Settings = Depends(get_app_settings),
    forecast_service: CongestionForecastService = Depends(get_forecast_service),
    live_manager: LiveTrafficManager = Depends(get_live_manager),
) -> dict:
    return {
        "mode": settings.active_provider_mode,
        "poll_interval_seconds": settings.traffic_poll_interval_seconds,
        "reroute_cooldown_seconds": settings.reroute_cooldown_seconds,
        "reroute_min_savings_seconds": settings.reroute_min_savings_seconds,
        "active_ws_sessions": live_manager.active_connections,
        "api_usage": metrics_collector.snapshot(),
        "ml_status": forecast_service.get_status().model_dump(mode="json"),
    }
