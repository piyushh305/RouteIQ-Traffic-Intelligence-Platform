"""Shared feature engineering for RouteIQ congestion forecasting."""

import numpy as np
import pandas as pd

FEATURE_COLUMNS: list[str] = [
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


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create lag, rolling, and cyclical temporal features grouped by road segment."""
    out = df.copy()
    out["timestamp_dt"] = pd.to_datetime(out["timestamp"])
    out = out.sort_values(["segment_id", "timestamp_dt"]).reset_index(drop=True)

    grp = out.groupby("segment_id")["current_speed"]
    out["speed_lag_1"] = grp.shift(1).bfill()
    out["speed_lag_3"] = grp.shift(3).bfill()
    out["rolling_mean_6"] = grp.transform(lambda s: s.rolling(6, min_periods=1).mean())
    out["speed_trend"] = out["current_speed"] - out["speed_lag_3"]
    out["speed_ratio"] = out["current_speed"] / np.maximum(out["free_flow_speed"], 1.0)

    hour_float = out["hour"] + out["minute"] / 60.0
    out["hour_sin"] = np.sin(2.0 * np.pi * hour_float / 24.0)
    out["hour_cos"] = np.cos(2.0 * np.pi * hour_float / 24.0)

    # Targets: 15 min (3 steps), 30 min (6 steps), 60 min (12 steps) ahead
    out["target_15m"] = grp.shift(-3)
    out["target_30m"] = grp.shift(-6)
    out["target_60m"] = grp.shift(-12)
    return out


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
    """Build a single-row feature DataFrame matching training columns for live inference."""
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
