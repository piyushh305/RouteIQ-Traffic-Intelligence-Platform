"""
Chronological Training & Evaluation Pipeline for RouteIQ AI/ML Models.

Trains:
1. XGBoost regressors for 15-minute, 30-minute, and 60-minute congestion speed forecasting
   (compared against a persistence baseline using MAE and RMSE on chronological splits).
2. Isolation Forest anomaly detector for unexpected speed drops & traffic disruptions.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, IsolationForest
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

try:
    from xgboost import XGBRegressor
    HAS_XGBOOST = True
except Exception:
    XGBRegressor = None  # type: ignore[assignment]
    HAS_XGBOOST = False

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.datasets.generate_synthetic_traffic import generate_synthetic_traffic_df
from ml.preprocessing.features import FEATURE_COLUMNS, engineer_features

HORIZONS = [
    (15, "target_15m", "xgb_15m.joblib"),
    (30, "target_30m", "xgb_30m.joblib"),
    (60, "target_60m", "xgb_60m.joblib"),
]


def train_and_evaluate(models_dir: Path | None = None) -> dict:
    if models_dir is None:
        models_dir = ROOT_DIR / "ml" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    raw_df = generate_synthetic_traffic_df(days=30, seed=42)
    feat_df = engineer_features(raw_df).dropna(subset=["target_15m", "target_30m", "target_60m"]).copy()

    # Chronological split by timestamp across all segments (70% train / 15% val / 15% test)
    unique_ts = np.sort(feat_df["timestamp_dt"].unique())
    n_ts = len(unique_ts)
    train_cutoff = unique_ts[int(n_ts * 0.70)]
    val_cutoff = unique_ts[int(n_ts * 0.85)]

    train_df = feat_df[feat_df["timestamp_dt"] <= train_cutoff]
    val_df = feat_df[(feat_df["timestamp_dt"] > train_cutoff) & (feat_df["timestamp_dt"] <= val_cutoff)]
    test_df = feat_df[feat_df["timestamp_dt"] > val_cutoff]

    X_train = train_df[FEATURE_COLUMNS]
    X_val = val_df[FEATURE_COLUMNS]
    X_test = test_df[FEATURE_COLUMNS]

    horizon_metrics: list[dict] = []
    all_beat_baseline = True

    for horizon_min, target_col, filename in HORIZONS:
        y_train = train_df[target_col]
        y_val = val_df[target_col]
        y_test = test_df[target_col]

        # Persistence baseline: future speed equals current speed
        persistence_pred = test_df["current_speed"].to_numpy()
        p_mae = float(mean_absolute_error(y_test, persistence_pred))
        p_rmse = float(root_mean_squared_error(y_test, persistence_pred))

        if HAS_XGBOOST and XGBRegressor is not None:
            model = XGBRegressor(
                n_estimators=220,
                max_depth=5,
                learning_rate=0.05,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=42,
                n_jobs=2,
                early_stopping_rounds=20,
            )
            model.fit(
                X_train,
                y_train,
                eval_set=[(X_val, y_val)],
                verbose=False,
            )
            model_family = "xgboost"
        else:
            model = HistGradientBoostingRegressor(
                max_iter=220,
                max_depth=6,
                learning_rate=0.05,
                random_state=42,
            )
            model.fit(X_train, y_train)
            model_family = "hist_gradient_boosting"

        xgb_pred = np.clip(model.predict(X_test), 5.0, test_df["free_flow_speed"].to_numpy() * 1.05)
        x_mae = float(mean_absolute_error(y_test, xgb_pred))
        x_rmse = float(root_mean_squared_error(y_test, xgb_pred))
        beats = (x_mae < p_mae) and (x_rmse < p_rmse)
        if not beats:
            all_beat_baseline = False

        joblib.dump(model, models_dir / filename)
        horizon_metrics.append(
            {
                "horizon_minutes": horizon_min,
                "artifact": filename,
                "xgboost_mae": round(x_mae, 3),
                "xgboost_rmse": round(x_rmse, 3),
                "persistence_mae": round(p_mae, 3),
                "persistence_rmse": round(p_rmse, 3),
                "beats_baseline": beats,
            }
        )

    # Train Isolation Forest on normal traffic conditions (no active incidents)
    normal_train = train_df[train_df["nearby_incidents"] == 0][
        ["speed_ratio", "speed_trend", "nearby_incidents"]
    ]
    iso_forest = IsolationForest(
        n_estimators=120,
        contamination=0.04,
        random_state=42,
    )
    iso_forest.fit(normal_train)
    joblib.dump(iso_forest, models_dir / "isolation_forest.joblib")

    metadata = {
        "model_version": f"routeiq-{model_family}-v1.0",
        "training_dataset": "synthetic_urban_traffic_30d (5-min intervals, 3 corridors)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "split_strategy": "chronological_70_15_15",
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "production_enabled": all_beat_baseline,
        "feature_names": FEATURE_COLUMNS,
        "horizon_metrics": horizon_metrics,
        "anomaly_detector_ready": True,
    }
    (models_dir / "model_metadata.json").write_text(json.dumps(metadata, indent=2))
    return metadata


if __name__ == "__main__":
    result = train_and_evaluate()
    print(json.dumps(result, indent=2))
