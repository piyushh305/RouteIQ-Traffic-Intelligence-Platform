"""Tests for ML forecasting gate, Isolation Forest anomaly labeling, and NLP advisory extraction."""

from datetime import datetime, timezone

from app.core.config import Settings
from app.ml.anomaly import AnomalyDetectorService
from app.ml.forecasting import CongestionForecastService
from app.ml.nlp_advisory import parse_traffic_advisory
from app.schemas.common import Coordinate, DataProvenance
from app.schemas.traffic import CongestionLevel, IncidentCategory, TrafficFlowSegment


def test_ml_forecasting_beats_baseline_and_outputs_3_horizons():
    settings = Settings()
    svc = CongestionForecastService(settings)
    status = svc.get_status()
    assert status.production_enabled is True
    assert len(status.horizon_metrics) == 3
    assert all(m.beats_baseline for m in status.horizon_metrics)

    res = svc.predict(
        segment_id="corridor-frc0",
        road_name="US-101",
        current_speed_kmh=42.0,
        free_flow_speed_kmh=90.0,
        nearby_incidents=1,
    )
    assert res.production_ml_enabled is True
    assert [f.horizon_minutes for f in res.forecasts] == [15, 30, 60]
    assert res.provenance == DataProvenance.ML_PREDICTED


def test_anomaly_detector_labels_suspected_not_confirmed_closure():
    svc = AnomalyDetectorService(Settings())
    seg = TrafficFlowSegment(
        segment_id="seg-anom",
        road_name="Market St",
        current_speed_kmh=14.0,
        free_flow_speed_kmh=65.0,
        speed_ratio=0.215,
        delay_seconds=360,
        confidence=0.9,
        road_closure=False,
        congestion_level=CongestionLevel.SEVERE,
        coordinates=[Coordinate(lat=37.78, lon=-122.41)],
        observed_at=datetime.now(timezone.utc),
    )
    alerts = svc.detect([seg], incidents=[])
    assert len(alerts) == 1
    assert alerts[0].provenance == DataProvenance.SUSPECTED_ANOMALY
    assert "Suspected Disruption" in alerts[0].status_label


def test_nlp_advisory_parser_extracts_closure_fields():
    raw = (
        "Bengaluru Traffic Police Advisory: All lanes closed on Outer Ring Road at Silk Board Junction due to "
        "emergency Metro girder work effective 14:30 until 21:00. Expect severe delays."
    )
    parsed = parse_traffic_advisory(raw, "Bengaluru Traffic Police")
    assert parsed.road_name == "Outer Ring Road"
    assert parsed.incident_type == IncidentCategory.ROAD_CLOSURE
    assert parsed.is_road_closure is True
    assert parsed.start_time_text == "14:30"
    assert parsed.expected_end_time_text == "21:00"
