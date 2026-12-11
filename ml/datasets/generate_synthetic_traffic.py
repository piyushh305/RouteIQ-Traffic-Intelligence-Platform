"""
Synthetic Urban Traffic Dataset Generator for RouteIQ ML Pipeline.

Note on Data Licensing:
Per TomTom API licensing terms, proprietary live traffic feeds are not stored permanently
for model training without explicit commercial rights. This module generates a clearly
labelled synthetic urban traffic time-series dataset (30 days at 5-minute resolution)
with realistic diurnal rush-hour curves, weekend patterns, weather drag, incident shocks,
and autoregressive speed dynamics.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd


def generate_synthetic_traffic_df(days: int = 30, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    steps_per_day = 288  # 5-minute intervals
    total_steps = days * steps_per_day
    start_dt = datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)

    roads = [
        {"segment_id": "corridor-frc0", "free_flow_speed": 95.0, "base_load": 0.22},
        {"segment_id": "corridor-frc1", "free_flow_speed": 72.0, "base_load": 0.28},
        {"segment_id": "corridor-frc2", "free_flow_speed": 54.0, "base_load": 0.34},
    ]

    records: list[dict] = []
    for road in roads:
        free_sp = road["free_flow_speed"]
        prev_shock = 0.0
        incident_timer = 0

        for step in range(total_steps):
            ts = start_dt + timedelta(minutes=5 * step)
            hour = ts.hour + ts.minute / 60.0
            dow = ts.weekday()
            is_weekend = 1 if dow >= 5 else 0

            # Morning peak (~8:30) and evening peak (~17:30)
            morning_peak = np.exp(-((hour - 8.5) ** 2) / 3.2)
            evening_peak = np.exp(-((hour - 17.5) ** 2) / 4.0)
            diurnal = (0.42 * morning_peak + 0.50 * evening_peak) * (0.45 if is_weekend else 1.0)

            weather_sev = float(rng.choice([0.0, 0.2, 0.5], p=[0.82, 0.13, 0.05]))
            if incident_timer > 0:
                nearby_incidents = 1
                incident_timer -= 1
            elif rng.random() < 0.012:
                nearby_incidents = 1
                incident_timer = int(rng.integers(4, 14))
            else:
                nearby_incidents = 0

            incident_drag = 0.28 * nearby_incidents
            target_congestion = min(0.85, road["base_load"] * 0.4 + diurnal + 0.18 * weather_sev + incident_drag)
            shock = 0.72 * prev_shock + float(rng.normal(0.0, 0.035))
            prev_shock = shock

            speed_factor = np.clip(1.0 - target_congestion + shock, 0.15, 1.02)
            current_speed = round(float(free_sp * speed_factor), 2)

            records.append(
                {
                    "timestamp": ts.isoformat(),
                    "segment_id": road["segment_id"],
                    "free_flow_speed": free_sp,
                    "current_speed": current_speed,
                    "nearby_incidents": nearby_incidents,
                    "weather_severity": weather_sev,
                    "hour": ts.hour,
                    "minute": ts.minute,
                    "day_of_week": dow,
                    "is_weekend": is_weekend,
                    "is_synthetic": True,
                }
            )

    return pd.DataFrame(records)


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent
    out_path = out_dir / "synthetic_traffic_30d.csv"
    df = generate_synthetic_traffic_df()
    df.to_csv(out_path, index=False)
    print(f"Generated {len(df)} synthetic rows at {out_path}")
