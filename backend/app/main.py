"""RouteIQ FastAPI application entry point."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.cache import HybridTTLCache
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.database.session import close_db, init_db
from app.ml.anomaly import AnomalyDetectorService
from app.ml.forecasting import CongestionForecastService
from app.providers.factory import ProviderRegistry
from app.traffic.polling import LiveTrafficManager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.log_level)

    cache = HybridTTLCache(redis_url=settings.redis_url)
    await cache.connect()
    await init_db()

    provider_registry = ProviderRegistry(settings=settings, cache=cache)
    forecast_service = CongestionForecastService(settings=settings)
    anomaly_service = AnomalyDetectorService(settings=settings)
    live_manager = LiveTrafficManager(settings=settings, registry=provider_registry)

    app.state.settings = settings
    app.state.cache = cache
    app.state.provider_registry = provider_registry
    app.state.forecast_service = forecast_service
    app.state.anomaly_service = anomaly_service
    app.state.live_manager = live_manager

    logger.info(
        "RouteIQ backend started (mode=%s, ml_enabled=%s)",
        settings.active_provider_mode,
        forecast_service.is_production_enabled,
    )
    try:
        yield
    finally:
        await provider_registry.close()
        await cache.close()
        await close_db()
        logger.info("RouteIQ backend shutdown complete")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="RouteIQ API",
        description="AI-Powered Real-Time Traffic Intelligence and Dynamic Route Optimization System",
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "detail": "An unexpected error occurred while processing your request.",
                "code": "internal_error",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    app.include_router(api_v1_router)

    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()
