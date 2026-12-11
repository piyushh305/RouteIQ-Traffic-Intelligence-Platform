"""SQLAlchemy ORM models for RouteIQ traffic, incidents, reports, ML registry, and metrics."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TrafficObservation(Base):
    __tablename__ = "traffic_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    segment_id: Mapped[str] = mapped_column(String(128), index=True)
    road_name: Mapped[str] = mapped_column(String(200), default="Road Segment")
    lat: Mapped[float] = mapped_column(Float, index=True)
    lon: Mapped[float] = mapped_column(Float, index=True)
    current_speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    free_flow_speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    road_closure: Mapped[bool] = mapped_column(Boolean, default=False)
    congestion_level: Mapped[str] = mapped_column(String(32), default="unknown")
    provenance: Mapped[str] = mapped_column(String(32), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class TrafficIncidentRecord(Base):
    __tablename__ = "traffic_incidents"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(32), index=True)
    title: Mapped[str] = mapped_column(String(256))
    description: Mapped[str] = mapped_column(Text, default="")
    road_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    lat: Mapped[float] = mapped_column(Float, index=True)
    lon: Mapped[float] = mapped_column(Float, index=True)
    is_road_closure: Mapped[bool] = mapped_column(Boolean, default=False)
    delay_seconds: Mapped[int] = mapped_column(Integer, default=0)
    provenance: Mapped[str] = mapped_column(String(32), index=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    source_name: Mapped[str] = mapped_column(String(128), default="RouteIQ")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CrowdsourcedReport(Base):
    __tablename__ = "crowdsourced_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    # Stored with privacy rounding (~3 decimal places, ~110m precision) to avoid sensitive location tracking
    lat_rounded: Mapped[float] = mapped_column(Float, index=True)
    lon_rounded: Mapped[float] = mapped_column(Float, index=True)
    road_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="unverified", index=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.35)
    corroboration_count: Mapped[int] = mapped_column(Integer, default=1)
    moderation_reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RouteCalculationLog(Base):
    __tablename__ = "route_calculations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    preference: Mapped[str] = mapped_column(String(32))
    provider_mode: Mapped[str] = mapped_column(String(16))
    recommended_route_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    alternatives_count: Mapped[int] = mapped_column(Integer, default=0)
    best_travel_time_seconds: Mapped[int] = mapped_column(Integer, default=0)
    best_distance_meters: Mapped[int] = mapped_column(Integer, default=0)
    closures_avoided: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class MLModelRegistry(Base):
    __tablename__ = "ml_model_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(128), index=True)
    version: Mapped[str] = mapped_column(String(64))
    horizon_minutes: Mapped[int] = mapped_column(Integer)
    mae: Mapped[float] = mapped_column(Float)
    rmse: Mapped[float] = mapped_column(Float)
    baseline_mae: Mapped[float] = mapped_column(Float)
    baseline_rmse: Mapped[float] = mapped_column(Float)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApiUsageLog(Base):
    __tablename__ = "api_usage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)
    endpoint: Mapped[str] = mapped_column(String(128), index=True)
    status_code: Mapped[int] = mapped_column(Integer, default=200)
    cache_status: Mapped[str] = mapped_column(String(16), default="miss")
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
