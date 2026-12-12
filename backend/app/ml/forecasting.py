"""ML congestion forecasting service (15, 30, 60 min) with baseline comparison gate."""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from typing import Any, Optional

import joblib
import numpy as np

from app.core.config import Settings
from app.schemas.common import DataProvenance, ProvenanceMetadata
from app.schemas.ml import (
    CongestionForecastResponse,
    HorizonForecast,
    HorizonMetric,
    MLModelStatus,
)
from app.traffic.analyzer import classify_congestion

logger = logging.getLogger(__name__)

# Ensure repo root is importable for shared feature engineering; fallback inline for isolated backend deploys
_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

try:
    from ml.preprocessing.features import FEATURE_COLUMNS, build_single_feature_row  # noqa: E402
except ImportError:
    import pandas as pd

    FEATURE_COLUMNS = [
        "current_speed",
        "free_flow_speed",
        "speed_ratio",
        "speed_lag_1",
        "speed_lag_3",
        "rolling_mean_6",
        "speed_trend",
        "hour_sin",
        "hour_cos",
        "day_of_week",
        "is_weekend",
        "nearby_incidents",
        "weather_severity",
    ]

    def build_single_feature_row(
        current_speed: float,
        free_flow_speed: float,
        hour: int,
        minute: int,
        day_of_week: int,
        nearby_incidents: int = 0,
        weather_severity: float = 0.0,
        recent_speeds: list[float] | None = None,
    ) -> pd.DataFrame:
        hist = recent_speeds or [current_speed]
        lag_1 = hist[-2] if len(hist) >= 2 else current_speed
        lag_3 = hist[-4] if len(hist) >= 4 else lag_1
        roll_6 = float(np.mean(hist[-6:])) if hist else current_speed
        trend = current_speed - lag_3
        ratio = current_speed / max(free_flow_speed, 1.0)
        hour_float = hour + minute / 60.0
        row = {
            "current_speed": float(current_speed),
            "free_flow_speed": float(free_flow_speed),
            "speed_ratio": float(ratio),
            "speed_lag_1": float(lag_1),
            "speed_lag_3": float(lag_3),
            "rolling_mean_6": float(roll_6),
            "speed_trend": float(trend),
            "hour_sin": float(np.sin(2.0 * np.pi * hour_float / 24.0)),
            "hour_cos": float(np.cos(2.0 * np.pi * hour_float / 24.0)),
            "day_of_week": int(day_of_week),
            "is_weekend": 1 if day_of_week >= 5 else 0,
            "nearby_incidents": int(nearby_incidents),
            "weather_severity": float(weather_severity),
        }
        return pd.DataFrame([row], columns=FEATURE_COLUMNS)


class CongestionForecastService:
    """Loads evaluated XGBoost models and enforces baseline-beating production gate."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._models_dir = self._resolve_models_dir(settings.ml_model_dir)
        self._models: dict[int, Any] = {}
        self._metadata: dict[str, Any] = {}
        self._load_artifacts()

    @staticmethod
    def _resolve_models_dir(configured: str) -> Path:
        p = Path(configured)
        if p.is_absolute():
            return p
        candidate_repo = _REPO_ROOT / "ml" / "models"
        if candidate_repo.exists():
            return candidate_repo
        return (Path.cwd() / configured).resolve()

    def _load_artifacts(self) -> None:
        meta_path = self._models_dir / "model_metadata.json"
        if not meta_path.exists():
            logger.warning("ML model metadata not found at %s; predictions gated off.", meta_path)
            return
        try:
            self._metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            for item in self._metadata.get("horizon_metrics", []):
                horizon = int(item["horizon_minutes"])
                artifact_path = self._models_dir / item["artifact"]
                if artifact_path.exists():
                    self._models[horizon] = joblib.load(artifact_path)
            logger.info("Loaded %d ML forecasting models (%s)", len(self._models), self._metadata.get("model_version"))
        except Exception as exc:
            logger.error("Failed loading ML artifacts: %s", exc)
            self._models.clear()

    @property
    def is_production_enabled(self) -> bool:
        if not self._models or not self._metadata:
            return False
        if self._settings.ml_enable_only_if_beats_baseline:
            return bool(self._metadata.get("production_enabled", False))
        return True

    def get_status(self) -> MLModelStatus:
        metrics = [
            HorizonMetric(
                horizon_minutes=m["horizon_minutes"],
                xgboost_mae=m["xgboost_mae"],
                xgboost_rmse=m["xgboost_rmse"],
                persistence_mae=m["persistence_mae"],
                persistence_rmse=m["persistence_rmse"],
                beats_baseline=m["beats_baseline"],
            )
            for m in self._metadata.get("horizon_metrics", [])
        ]
        return MLModelStatus(
            model_version=str(self._metadata.get("model_version", "untrained")),
            training_dataset=str(self._metadata.get("training_dataset", "none")),
            trained_at=self._metadata.get("trained_at"),
            production_enabled=self.is_production_enabled,
            feature_names=list(self._metadata.get("feature_names", FEATURE_COLUMNS)),
            horizon_metrics=metrics,
            anomaly_detector_ready=(self._models_dir / "isolation_forest.joblib").exists(),
        )

    def predict(
        self,
        segment_id: str,
        road_name: str,
        current_speed_kmh: float,
        free_flow_speed_kmh: float,
        nearby_incidents: int = 0,
        weather_severity: float = 0.0,
        recent_speeds: Optional[list[float]] = None,
        timestamp: Optional[datetime] = None,
    ) -> CongestionForecastResponse:
        now = timestamp or datetime.now(timezone.utc)
        free_sp = max(10.0, free_flow_speed_kmh)
        curr_sp = max(0.0, min(free_sp * 1.1, current_speed_kmh))

        X = build_single_feature_row(
            current_speed=curr_sp,
            free_flow_speed=free_sp,
            hour=now.hour,
            minute=now.minute,
            day_of_week=now.weekday(),
            nearby_incidents=nearby_incidents,
            weather_severity=weather_severity,
            recent_speeds=recent_speeds,
        )

        forecasts: list[HorizonForecast] = []
        metrics_by_h = {
            m["horizon_minutes"]: m for m in self._metadata.get("horizon_metrics", [])
        }
        prod_enabled = self.is_production_enabled

        for horizon in (15, 30, 60):
            metric = metrics_by_h.get(horizon, {})
            rmse = float(metric.get("xgboost_rmse", 6.5))
            model = self._models.get(horizon)

            if prod_enabled and model is not None:
                pred = float(np.clip(model.predict(X)[0], 5.0, free_sp * 1.05))
                model_label = str(self._metadata.get("model_version", "xgboost"))
            else:
                pred = round(curr_sp, 2)
                model_label = "persistence-baseline-fallback"

            cong, _ = classify_congestion(pred, free_sp, road_closure=False)
            forecasts.append(
                HorizonForecast(
                    horizon_minutes=horizon,
                    predicted_speed_kmh=round(pred, 1),
                    baseline_persistence_kmh=round(curr_sp, 1),
                    free_flow_speed_kmh=round(free_sp, 1),
                    predicted_congestion=cong,
                    confidence_interval_low=round(max(5.0, pred - 1.28 * rmse), 1),
                    confidence_interval_high=round(min(free_sp * 1.05, pred + 1.28 * rmse), 1),
                    model_used=model_label,
                )
            )

        gate_note = (
            "ML forecasting active: XGBoost outperformed persistence baseline on held-out chronological MAE & RMSE."
            if prod_enabled
            else "ML predictions gated off: trained model unavailable or did not outperform baseline; showing persistence baseline."
        )

        return CongestionForecastResponse(
            segment_id=segment_id,
            road_name=road_name,
            current_speed_kmh=round(curr_sp, 1),
            free_flow_speed_kmh=round(free_sp, 1),
            production_ml_enabled=prod_enabled,
            evaluation_gate_note=gate_note,
            forecasts=forecasts,
            provenance=DataProvenance.ML_PREDICTED,
            generated_at=now,
            metadata=ProvenanceMetadata(
                mode="ml",
                provenance=DataProvenance.ML_PREDICTED,
                is_simulated=False,
                is_stale=False,
                label="ML Forecast (XGBoost vs Persistence Baseline)",
                last_refreshed_at=now,
                warning="Forecasts are statistical estimates trained on synthetic urban traffic patterns.",
            ),
        )
