"""Schemas for privacy-safe crowdsourced incident reporting and moderation."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import Coordinate, DataProvenance, ProvenanceMetadata
from app.schemas.traffic import IncidentCategory


class ModerationStatus(str, Enum):
    UNVERIFIED = "unverified"
    CORROBORATED = "corroborated"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class CrowdsourcedReportCreate(BaseModel):
    category: IncidentCategory
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    road_name: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=400)


class CrowdsourcedReportItem(BaseModel):
    id: str
    category: IncidentCategory
    position: Coordinate  # Privacy-rounded coordinates (~110m precision)
    road_name: Optional[str] = None
    description: Optional[str] = None
    status: ModerationStatus
    provenance: DataProvenance = DataProvenance.USER_UNVERIFIED
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    corroboration_count: int = Field(default=1, ge=1)
    created_at: datetime
    expires_at: datetime


class CrowdsourcedReportResponse(BaseModel):
    report: CrowdsourcedReportItem
    merged_with_existing: bool = False
    message: str
    metadata: ProvenanceMetadata


class CrowdsourcedReportListResponse(BaseModel):
    reports: list[CrowdsourcedReportItem]
    metadata: ProvenanceMetadata


class ModerationActionRequest(BaseModel):
    status: ModerationStatus
    reason: Optional[str] = Field(default=None, max_length=200)
