"""Isolation Forest road blockage & disruption anomaly detector."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.core.config import Settings
from app.routing.geometry import haversine_meters
from app.schemas.common import DataProvenance
from app.schemas.traffic import (
    AnomalyAlert,
    TrafficFlowSegment,
    TrafficIncidentItem,
)

logger = logging.getLogger(__name__)
_REPO_ROOT = Path(__file__).resolve().parents[3]


class AnomalyDetectorService:
    """Identifies abnormal traffic slowdowns strictly labelled as 'Suspected Disruption'."""

    def __init__(self, settings: Settings) -> None:
        self._models_dir = _REPO_ROOT / "ml" / "models"
        if Path(settings.ml_model_dir).is_absolute():
            self._models_dir = Path(settings.ml_model_dir)
        self._model: Any = None
        self._load_model()

    def _load_model(self) -> None:
        path = self._models_dir / "isolation_forest.joblib"
        if path.exists():
            try:
                self._model = joblib.load(path)
            except Exception as exc:
                logger.warning("Could not load Isolation Forest artifact: %s", exc)

    def detect(
        self,
        segments: list[TrafficFlowSegment],
        incidents: list[TrafficIncidentItem],
    ) -> list[AnomalyAlert]:
        """Flag anomalous segments without misclassifying them as confirmed closures."""
        now = datetime.now(timezone.utc)
        alerts: list[AnomalyAlert] = []

        for seg in segments:
            if seg.road_closure:
                # Confirmed closures are handled as confirmed disruptions, not unconfirmed anomalies
                continue
            if seg.current_speed_kmh is None or seg.free_flow_speed_kmh is None or seg.free_flow_speed_kmh <= 0:
                continue

            ratio = seg.current_speed_kmh / seg.free_flow_speed_kmh
            center = seg.coordinates[len(seg.coordinates) // 2] if seg.coordinates else None
            if center is None:
                continue

            nearby_inc = sum(
                1 for inc in incidents if haversine_meters(center, inc.position) <= 450.0
            )
            speed_drop_pct = max(0.0, (1.0 - ratio) * 100.0)
            est_trend = -(seg.free_flow_speed_kmh - seg.current_speed_kmh) * 0.45

            is_anomalous = False
            score = 0.0
            if self._model is not None:
                feat = pd.DataFrame(
                    [
                        {
                            "speed_ratio": ratio,
                            "speed_trend": est_trend,
                            "nearby_incidents": nearby_inc,
                        }
                    ]
                )
                pred = int(self._model.predict(feat)[0])  # -1 = outlier
                raw_score = float(self._model.decision_function(feat)[0])
                score = round(max(0.0, min(1.0, 0.5 - raw_score)), 3)
                is_anomalous = pred == -1 or (ratio < 0.42 and seg.confidence >= 0.65)
            else:
                score = round(min(1.0, max(0.0, 1.0 - ratio)), 3)
                is_anomalous = ratio < 0.45 and seg.confidence >= 0.65

            if not is_anomalous:
                continue

            reason_parts = [
                f"Observed speed ({seg.current_speed_kmh:.0f} km/h) is {speed_drop_pct:.0f}% below free-flow ({seg.free_flow_speed_kmh:.0f} km/h)"
            ]
            if seg.delay_seconds >= 120:
                reason_parts.append(f"delay +{seg.delay_seconds // 60} min")
            if nearby_inc == 0:
                reason_parts.append("with no matching confirmed incident feed")

            alerts.append(
                AnomalyAlert(
                    id=f"anom-{seg.segment_id}",
                    segment_id=seg.segment_id,
                    road_name=seg.road_name,
                    position=center,
                    anomaly_score=score,
                    current_speed_kmh=round(seg.current_speed_kmh, 1),
                    expected_speed_kmh=round(seg.free_flow_speed_kmh, 1),
                    speed_drop_pct=round(speed_drop_pct, 1),
                    confidence=round(min(0.85, seg.confidence * 0.85), 2),
                    provenance=DataProvenance.SUSPECTED_ANOMALY,
                    status_label="Suspected Disruption — Unconfirmed",
                    reason="; ".join(reason_parts) + ".",
                    detected_at=now,
                )
            )

        return alerts
