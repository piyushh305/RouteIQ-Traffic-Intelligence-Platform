"""Schemas for traffic flow, incidents, congestion classification, and anomalies."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import Coordinate, DataProvenance, ProvenanceMetadata


class CongestionLevel(str, Enum):
    CLEAR = "clear"
    MODERATE = "moderate"
    HEAVY = "heavy"
    SEVERE = "severe"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class IncidentCategory(str, Enum):
    ACCIDENT = "accident"
    ROAD_CLOSURE = "road_closure"
    CONSTRUCTION = "construction"
    LANE_RESTRICTION = "lane_restriction"
    TRAFFIC_JAM = "traffic_jam"
    WEATHER = "weather"
    HAZARD = "hazard"
    OTHER = "other"


class IncidentSeverity(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class TrafficFlowSegment(BaseModel):
    segment_id: str
    road_name: str = "Road Segment"
    frc: Optional[str] = None
    current_speed_kmh: Optional[float] = Field(default=None, ge=0.0)
    free_flow_speed_kmh: Optional[float] = Field(default=None, gt=0.0)
    speed_ratio: Optional[float] = Field(default=None, ge=0.0)
    current_travel_time_sec: Optional[int] = Field(default=None, ge=0)
    free_flow_travel_time_sec: Optional[int] = Field(default=None, ge=0)
    delay_seconds: int = Field(default=0, ge=0)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    road_closure: bool = False
    congestion_level: CongestionLevel = CongestionLevel.UNKNOWN
    coordinates: list[Coordinate] = Field(default_factory=list)
    provenance: DataProvenance = DataProvenance.DEMO_SIMULATED
    observed_at: datetime


class TrafficIncidentItem(BaseModel):
    id: str
    category: IncidentCategory
    severity: IncidentSeverity
    title: str
    description: str
    road_name: Optional[str] = None
    from_location: Optional[str] = None
    to_location: Optional[str] = None
    delay_seconds: int = Field(default=0, ge=0)
    is_road_closure: bool = False
    position: Coordinate
    geometry_points: list[Coordinate] = Field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    provenance: DataProvenance
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    verified: bool = True
    source_name: str = "TomTom Traffic"


class AnomalyAlert(BaseModel):
    id: str
    segment_id: str
    road_name: str
    position: Coordinate
    anomaly_score: float
    current_speed_kmh: float
    expected_speed_kmh: float
    speed_drop_pct: float
    confidence: float = Field(..., ge=0.0, le=1.0)
    provenance: DataProvenance = DataProvenance.SUSPECTED_ANOMALY
    status_label: str = "Suspected Disruption — Unconfirmed"
    reason: str
    detected_at: datetime


class TrafficFlowResponse(BaseModel):
    segments: list[TrafficFlowSegment]
    metadata: ProvenanceMetadata


class TrafficIncidentsResponse(BaseModel):
    incidents: list[TrafficIncidentItem]
    metadata: ProvenanceMetadata


class TrafficAnomaliesResponse(BaseModel):
    anomalies: list[AnomalyAlert]
    metadata: ProvenanceMetadata


class TrafficStatusSummary(BaseModel):
    overall_congestion: CongestionLevel
    average_speed_ratio: Optional[float] = None
    active_incidents_count: int
    confirmed_closures_count: int
    suspected_anomalies_count: int
    unverified_reports_count: int
    segments_monitored: int
    metadata: ProvenanceMetadata
