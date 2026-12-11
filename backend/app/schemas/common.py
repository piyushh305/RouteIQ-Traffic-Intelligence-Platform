"""Shared Pydantic schemas and data provenance definitions."""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class DataProvenance(str, Enum):
    """Explicit classification of data source and reliability."""

    LIVE_VERIFIED = "live_verified"
    DEMO_SIMULATED = "demo_simulated"
    CACHED_STALE = "cached_stale"
    USER_UNVERIFIED = "user_unverified"
    SUSPECTED_ANOMALY = "suspected_anomaly"
    ML_PREDICTED = "ml_predicted"


class Coordinate(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)


class BoundingBox(BaseModel):
    min_lon: float = Field(..., ge=-180.0, le=180.0)
    min_lat: float = Field(..., ge=-90.0, le=90.0)
    max_lon: float = Field(..., ge=-180.0, le=180.0)
    max_lat: float = Field(..., ge=-90.0, le=90.0)


class ProvenanceMetadata(BaseModel):
    mode: str = Field(..., description="'live' or 'demo'")
    provenance: DataProvenance
    is_simulated: bool
    is_stale: bool = False
    label: str
    last_refreshed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    warning: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    detail: str
    code: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
