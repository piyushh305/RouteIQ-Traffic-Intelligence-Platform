"""Application configuration for RouteIQ loaded from environment variables."""

from functools import lru_cache
import os
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized typed configuration for RouteIQ backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "RouteIQ"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Mode: "auto" selects live when TOMTOM_API_KEY is non-empty, else demo.
    routeiq_mode: Literal["auto", "live", "demo"] = "auto"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # TomTom API credentials & client resilience
    tomtom_api_key: str = ""
    default_country_set: str = "IN"
    default_language: str = "en-GB"
    tomtom_request_timeout_seconds: float = Field(default=15.0, ge=1.0, le=30.0)
    tomtom_max_retries: int = Field(default=2, ge=0, le=5)
    tomtom_rate_limit_per_min: int = Field(default=60, ge=1, le=1000)

    # Polling, caching & rerouting thresholds
    traffic_poll_interval_seconds: int = Field(default=60, ge=30, le=300)
    cache_ttl_flow_seconds: int = Field(default=60, ge=15, le=300)
    cache_ttl_incidents_seconds: int = Field(default=60, ge=15, le=300)
    cache_ttl_route_seconds: int = Field(default=45, ge=15, le=300)
    cache_ttl_search_seconds: int = Field(default=300, ge=60, le=3600)
    reroute_cooldown_seconds: int = Field(default=90, ge=30, le=600)
    reroute_min_savings_seconds: int = Field(default=120, ge=30, le=900)

    # Database & cache
    database_url: str = "sqlite+aiosqlite:///./routeiq.db"
    redis_url: str = ""

    # ML
    ml_model_dir: str = "../ml/models"
    ml_enable_only_if_beats_baseline: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def active_provider_mode(self) -> Literal["live", "demo"]:
        if self.routeiq_mode == "demo":
            return "demo"
        if self.routeiq_mode == "live":
            return "live" if self.tomtom_api_key.strip() else "demo"
        return "live" if self.tomtom_api_key.strip() else "demo"

    @property
    def is_demo_mode(self) -> bool:
        return self.active_provider_mode == "demo"

    @property
    def effective_database_url(self) -> str:
        # Vercel Functions have a read-only filesystem outside /tmp
        if os.getenv("VERCEL") and self.database_url.startswith("sqlite+aiosqlite:///./"):
            return "sqlite+aiosqlite:////tmp/routeiq.db"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
