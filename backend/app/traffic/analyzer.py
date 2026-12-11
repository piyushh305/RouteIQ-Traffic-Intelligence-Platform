"""Traffic flow classification and status aggregation logic."""

from typing import Optional

from app.schemas.traffic import (
    AnomalyAlert,
    CongestionLevel,
    TrafficFlowSegment,
    TrafficIncidentItem,
    TrafficStatusSummary,
)
from app.schemas.common import ProvenanceMetadata


def classify_congestion(
    current_speed: Optional[float],
    free_flow_speed: Optional[float],
    road_closure: bool = False,
) -> tuple[CongestionLevel, Optional[float]]:
    """Classify road congestion from current vs free-flow speed, handling edge cases safely."""
    if road_closure:
        return CongestionLevel.CLOSED, 0.0

    if (
        current_speed is None
        or free_flow_speed is None
        or free_flow_speed <= 0.0
        or current_speed < 0.0
    ):
        return CongestionLevel.UNKNOWN, None

    ratio = min(1.5, current_speed / free_flow_speed)
    if ratio >= 0.80:
        return CongestionLevel.CLEAR, round(ratio, 3)
    if ratio >= 0.55:
        return CongestionLevel.MODERATE, round(ratio, 3)
    if ratio >= 0.30:
        return CongestionLevel.HEAVY, round(ratio, 3)
    return CongestionLevel.SEVERE, round(ratio, 3)


def summarize_traffic_status(
    segments: list[TrafficFlowSegment],
    incidents: list[TrafficIncidentItem],
    anomalies: list[AnomalyAlert],
    unverified_reports_count: int,
    metadata: ProvenanceMetadata,
) -> TrafficStatusSummary:
    """Aggregate segment speeds, closures, incidents, and anomalies into an area status."""
    ratios = [s.speed_ratio for s in segments if s.speed_ratio is not None and not s.road_closure]
    avg_ratio = round(sum(ratios) / len(ratios), 3) if ratios else None

    confirmed_closures = sum(
        1 for inc in incidents if inc.is_road_closure and inc.verified
    ) + sum(1 for seg in segments if seg.road_closure)

    if confirmed_closures > 0 and avg_ratio is not None and avg_ratio < 0.45:
        overall = CongestionLevel.SEVERE
    elif avg_ratio is None:
        overall = CongestionLevel.UNKNOWN
    elif avg_ratio >= 0.80:
        overall = CongestionLevel.CLEAR
    elif avg_ratio >= 0.55:
        overall = CongestionLevel.MODERATE
    elif avg_ratio >= 0.30:
        overall = CongestionLevel.HEAVY
    else:
        overall = CongestionLevel.SEVERE

    return TrafficStatusSummary(
        overall_congestion=overall,
        average_speed_ratio=avg_ratio,
        active_incidents_count=len(incidents),
        confirmed_closures_count=confirmed_closures,
        suspected_anomalies_count=len(anomalies),
        unverified_reports_count=unverified_reports_count,
        segments_monitored=len(segments),
        metadata=metadata,
    )
