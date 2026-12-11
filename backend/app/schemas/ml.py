"""Schemas for ML congestion forecasting, evaluation metrics, and NLP advisory parsing."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import DataProvenance, ProvenanceMetadata
from app.schemas.traffic import CongestionLevel, IncidentCategory, IncidentSeverity


class HorizonForecast(BaseModel):
    horizon_minutes: int
    predicted_speed_kmh: float
    baseline_persistence_kmh: float
    free_flow_speed_kmh: float
    predicted_congestion: CongestionLevel
    confidence_interval_low: float
    confidence_interval_high: float
    model_used: str


class CongestionForecastResponse(BaseModel):
    segment_id: str
    road_name: str
    current_speed_kmh: float
    free_flow_speed_kmh: float
    production_ml_enabled: bool
    evaluation_gate_note: str
    forecasts: list[HorizonForecast]
    provenance: DataProvenance = DataProvenance.ML_PREDICTED
    generated_at: datetime
    metadata: ProvenanceMetadata


class HorizonMetric(BaseModel):
    horizon_minutes: int
    xgboost_mae: float
    xgboost_rmse: float
    persistence_mae: float
    persistence_rmse: float
    beats_baseline: bool


class MLModelStatus(BaseModel):
    model_version: str
    training_dataset: str
    trained_at: Optional[str] = None
    production_enabled: bool
    feature_names: list[str]
    horizon_metrics: list[HorizonMetric]
    anomaly_detector_ready: bool


class AdvisoryParseRequest(BaseModel):
    raw_text: str = Field(..., min_length=10, max_length=3000)
    source_name: str = Field(default="Official Traffic Advisory Feed", max_length=120)


class ParsedAdvisoryIncident(BaseModel):
    road_name: str
    incident_type: IncidentCategory
    location_text: str
    start_time_text: Optional[str] = None
    expected_end_time_text: Optional[str] = None
    severity: IncidentSeverity
    source: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    is_road_closure: bool
    extracted_keywords: list[str]
    provenance: DataProvenance = DataProvenance.LIVE_VERIFIED


class AdvisoryParseResponse(BaseModel):
    parsed: ParsedAdvisoryIncident
    metadata: ProvenanceMetadata
