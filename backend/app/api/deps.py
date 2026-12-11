"""Dependency injection helpers accessing FastAPI app state."""

from fastapi import Request

from app.core.cache import HybridTTLCache
from app.core.config import Settings
from app.ml.anomaly import AnomalyDetectorService
from app.ml.forecasting import CongestionForecastService
from app.providers.factory import ProviderRegistry
from app.traffic.polling import LiveTrafficManager


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_cache(request: Request) -> HybridTTLCache:
    return request.app.state.cache


def get_provider_registry(request: Request) -> ProviderRegistry:
    return request.app.state.provider_registry


def get_forecast_service(request: Request) -> CongestionForecastService:
    return request.app.state.forecast_service


def get_anomaly_service(request: Request) -> AnomalyDetectorService:
    return request.app.state.anomaly_service


def get_live_manager(request: Request) -> LiveTrafficManager:
    return request.app.state.live_manager
