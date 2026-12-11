"""Independent route-ranking engine, disruption intersection, explanations, and dynamic rerouter."""

from datetime import datetime, timezone
import math
from typing import Optional

from app.core.config import Settings
from app.routing.geometry import min_distance_to_polyline_meters, point_to_segment_distance_meters
from app.schemas.common import Coordinate, ProvenanceMetadata
from app.schemas.routing import (
    RerouteCheckRequest,
    RerouteDecision,
    RouteOption,
    RoutePreference,
)
from app.schemas.traffic import AnomalyAlert, IncidentSeverity, TrafficIncidentItem

CORRIDOR_INTERSECTION_METERS = 150.0
CLOSURE_INTERSECTION_METERS = 30.0
DEVIATION_THRESHOLD_METERS = 350.0

_SEVERITY_PENALTY = {
    IncidentSeverity.LOW: 0.05,
    IncidentSeverity.MODERATE: 0.15,
    IncidentSeverity.HIGH: 0.35,
    IncidentSeverity.CRITICAL: 0.70,
}

_CONGESTION_SCORE = {
    "clear": 0.0,
    "moderate": 0.25,
    "heavy": 0.60,
    "severe": 0.90,
    "closed": 1.0,
    "unknown": 0.35,
}


def _same_direction_as_route(pts: list[Coordinate], route_coords: list[Coordinate]) -> bool:
    """Check whether multi-point incident geometry aligns with the route's travel direction."""
    if len(pts) < 2 or len(route_coords) < 2:
        return True
    ivx = pts[-1].lon - pts[0].lon
    ivy = pts[-1].lat - pts[0].lat
    imag = math.hypot(ivx, ivy)
    if imag <= 1e-8:
        return True

    mid = pts[len(pts) // 2]
    best_idx = 0
    best_dist = float("inf")
    for idx in range(len(route_coords) - 1):
        d = point_to_segment_distance_meters(mid, route_coords[idx], route_coords[idx + 1])
        if d < best_dist:
            best_dist = d
            best_idx = idx

    rvx = route_coords[best_idx + 1].lon - route_coords[best_idx].lon
    rvy = route_coords[best_idx + 1].lat - route_coords[best_idx].lat
    rmag = math.hypot(rvx, rvy)
    if rmag <= 1e-8:
        return True

    cos_theta = (ivx * rvx + ivy * rvy) / (imag * rmag)
    # Must align forward along our carriageway (not opposite lane or perpendicular cross street)
    return cos_theta >= 0.70


def _closure_intersects_carriageway(inc: TrafficIncidentItem, route_coords: list[Coordinate]) -> bool:
    """Return True only when a confirmed closure lies directly along the route carriageway and direction."""
    if not (inc.is_road_closure and inc.verified):
        return False
    pts = inc.geometry_points if inc.geometry_points else [inc.position]
    if len(pts) >= 2:
        close_pts = sum(
            1 for pt in pts if min_distance_to_polyline_meters(pt, route_coords) <= CLOSURE_INTERSECTION_METERS
        )
        return close_pts >= 2 and _same_direction_as_route(pts, route_coords)
    return min_distance_to_polyline_meters(inc.position, route_coords) <= CLOSURE_INTERSECTION_METERS


def attach_relevant_disruptions(
    routes: list[RouteOption],
    incidents: list[TrafficIncidentItem],
    anomalies: list[AnomalyAlert],
) -> list[RouteOption]:
    """Check geometric corridor intersection for each route against incidents & anomalies."""
    for route in routes:
        matched_incidents: list[TrafficIncidentItem] = []
        blocking_closures: list[TrafficIncidentItem] = []
        for inc in incidents:
            dist = min_distance_to_polyline_meters(inc.position, route.coordinates)
            if dist > CORRIDOR_INTERSECTION_METERS and len(inc.geometry_points) > 1:
                dist = min(
                    min_distance_to_polyline_meters(pt, route.coordinates)
                    for pt in inc.geometry_points
                )
            if dist <= CORRIDOR_INTERSECTION_METERS:
                if inc.is_road_closure and inc.verified:
                    if _closure_intersects_carriageway(inc, route.coordinates):
                        matched_incidents.append(inc)
                        blocking_closures.append(inc)
                else:
                    matched_incidents.append(inc)

        route.relevant_incidents = matched_incidents
        if blocking_closures:
            route.has_confirmed_closure = True

        route.has_suspected_anomaly = any(
            min_distance_to_polyline_meters(anom.position, route.coordinates) <= CORRIDOR_INTERSECTION_METERS
            for anom in anomalies
        )

        if route.has_confirmed_closure:
            route.is_available = False
            route.availability_status = "Blocked — Confirmed Road Closure"
            closure_names = [
                inc.road_name or inc.title
                for inc in blocking_closures
            ]
            reason_target = closure_names[0] if closure_names else route.name
            route.exclusion_reason = f"Excluded from recommendation due to confirmed road closure on {reason_target}."
        else:
            route.is_available = True
            route.availability_status = (
                "Caution — Suspected Disruption"
                if route.has_suspected_anomaly
                else "Available"
            )
            route.exclusion_reason = None

    return routes


def rank_routes(
    routes: list[RouteOption],
    preference: RoutePreference,
    incidents: list[TrafficIncidentItem],
    anomalies: list[AnomalyAlert],
    predicted_delay_by_route: Optional[dict[str, int]] = None,
) -> tuple[list[RouteOption], Optional[str]]:
    """Rank route alternatives without double-counting provider-included delay."""
    if not routes:
        return [], None

    attach_relevant_disruptions(routes, incidents, anomalies)
    predicted_delay_by_route = predicted_delay_by_route or {}

    available = [r for r in routes if r.is_available]
    pool = available if available else routes

    min_time = max(1, min(r.travel_time_seconds for r in pool))
    min_dist = max(1, min(r.distance_meters for r in pool))
    max_delay = max(1, max(r.traffic_delay_seconds for r in pool))

    for route in routes:
        pred_extra = predicted_delay_by_route.get(route.route_id, 0)
        route.predicted_extra_delay_seconds = pred_extra

        if not route.is_available:
            route.score = 9999.0
            continue

        # Effective time includes only *additional* ML-predicted future delay beyond current provider ETA
        effective_time = route.travel_time_seconds + pred_extra
        time_norm = effective_time / float(min_time)
        dist_norm = route.distance_meters / float(min_dist)
        delay_norm = route.traffic_delay_seconds / float(max_delay)
        cong_penalty = _CONGESTION_SCORE.get(route.congestion_level.value, 0.35)
        incident_penalty = sum(
            _SEVERITY_PENALTY.get(inc.severity, 0.1) * (1.0 if inc.verified else 0.4)
            for inc in route.relevant_incidents
        )
        anomaly_penalty = 0.20 if route.has_suspected_anomaly else 0.0
        confidence_penalty = (1.0 - route.data_confidence) * 0.4

        if preference == RoutePreference.FASTEST:
            score = time_norm + 0.12 * incident_penalty + 0.08 * anomaly_penalty + 0.05 * confidence_penalty
        elif preference == RoutePreference.SHORTEST:
            score = dist_norm + 0.15 * time_norm + 0.10 * incident_penalty
        elif preference == RoutePreference.LEAST_CONGESTED:
            score = (
                0.45 * cong_penalty
                + 0.30 * delay_norm
                + 0.35 * incident_penalty
                + 0.25 * time_norm
                + anomaly_penalty
            )
        else:  # BALANCED
            score = (
                0.55 * time_norm
                + 0.20 * dist_norm
                + 0.15 * (cong_penalty + incident_penalty)
                + 0.10 * (delay_norm + confidence_penalty + anomaly_penalty)
            )
        route.score = round(score, 4)

    # Sort available routes first by score, then blocked routes
    sorted_routes = sorted(routes, key=lambda r: (0 if r.is_available else 1, r.score, r.travel_time_seconds))

    recommended_id: Optional[str] = None
    blocked_routes = [r for r in sorted_routes if not r.is_available]
    available_sorted = [r for r in sorted_routes if r.is_available]

    for idx, route in enumerate(sorted_routes):
        route.rank = idx + 1
        route.is_recommended = idx == 0 and route.is_available

    if available_sorted:
        best = available_sorted[0]
        recommended_id = best.route_id
        best.recommendation_reason = _build_recommendation_reason(
            best=best,
            other_available=available_sorted[1:],
            blocked_routes=blocked_routes,
            preference=preference,
        )
        for alt in available_sorted[1:]:
            diff_min = round((alt.travel_time_seconds - best.travel_time_seconds) / 60.0)
            if diff_min > 0:
                alt.recommendation_reason = f"Alternative route (~{diff_min} min slower than recommended)."
            elif alt.distance_meters < best.distance_meters:
                alt.recommendation_reason = "Shorter distance alternative with higher congestion or lower confidence."
            else:
                alt.recommendation_reason = "Viable backup corridor."
    for blocked in blocked_routes:
        blocked.recommendation_reason = blocked.exclusion_reason or "Route blocked by confirmed closure."

    return sorted_routes, recommended_id


def _build_recommendation_reason(
    best: RouteOption,
    other_available: list[RouteOption],
    blocked_routes: list[RouteOption],
    preference: RoutePreference,
) -> str:
    parts: list[str] = []
    if blocked_routes:
        closed_names = ", ".join(r.name.split("(")[0].strip() for r in blocked_routes[:2])
        parts.append(f"avoids a confirmed road closure on {closed_names}")

    if other_available:
        next_best = min(other_available, key=lambda r: r.travel_time_seconds)
        saved_min = round((next_best.travel_time_seconds - best.travel_time_seconds) / 60.0)
        if saved_min >= 1:
            parts.append(f"saves approximately {saved_min} min compared with the next available route")
        elif preference == RoutePreference.SHORTEST:
            parts.append("provides the shortest available distance")
        elif preference == RoutePreference.LEAST_CONGESTED:
            parts.append("offers the lowest traffic congestion along the corridor")
    elif not parts:
        parts.append(f"best matches your {preference.value.replace('_', ' ')} preference")

    if best.has_suspected_anomaly:
        parts.append("note: a suspected traffic anomaly was detected nearby (unconfirmed)")

    if not parts:
        return "Recommended as the most reliable clear corridor currently available."
    joined = " and ".join(parts[:2])
    suffix = f" ({parts[2]})" if len(parts) > 2 else ""
    return f"Recommended because it {joined}{suffix}."


def evaluate_reroute(
    req: RerouteCheckRequest,
    ranked_routes: list[RouteOption],
    metadata: ProvenanceMetadata,
    settings: Settings,
) -> RerouteDecision:
    """Determine whether active navigation should trigger an automatic reroute."""
    now = datetime.now(timezone.utc)
    if req.last_reroute_at is not None:
        elapsed = (now - req.last_reroute_at).total_seconds()
        if elapsed < settings.reroute_cooldown_seconds:
            remaining = int(round(settings.reroute_cooldown_seconds - elapsed))
            return RerouteDecision(
                should_reroute=False,
                trigger_reason="Cooldown active; suppressing frequent reroute oscillation.",
                cooldown_active=True,
                cooldown_remaining_seconds=max(1, remaining),
                metadata=metadata,
            )

    current_match = next((r for r in ranked_routes if r.route_id == req.current_route_id), None)
    best_available = next((r for r in ranked_routes if r.is_available), None)

    if best_available is None:
        return RerouteDecision(
            should_reroute=False,
            trigger_reason="No clear alternative route is currently available.",
            metadata=metadata,
        )

    # Trigger 1: Confirmed closure on active route
    if current_match is not None and current_match.has_confirmed_closure:
        saved = max(0, current_match.travel_time_seconds - best_available.travel_time_seconds)
        return RerouteDecision(
            should_reroute=True,
            trigger_reason=f"Confirmed road closure detected on {current_match.name}. Switching to {best_available.name}.",
            time_saved_seconds=saved,
            new_recommended_route=best_available,
            metadata=metadata,
        )

    # Trigger 2: Off-route user deviation
    if req.user_position is not None and current_match is not None:
        dev_m = min_distance_to_polyline_meters(req.user_position, current_match.coordinates)
        if dev_m > DEVIATION_THRESHOLD_METERS:
            return RerouteDecision(
                should_reroute=True,
                trigger_reason=f"Route deviation detected ({int(dev_m)}m off corridor). Recalculating optimal path.",
                time_saved_seconds=max(0, req.current_travel_time_seconds - best_available.travel_time_seconds),
                new_recommended_route=best_available,
                metadata=metadata,
            )

    # Trigger 3: Significant travel time savings on better alternative
    baseline_time = current_match.travel_time_seconds if current_match else req.current_travel_time_seconds
    time_saved = baseline_time - best_available.travel_time_seconds
    if best_available.route_id != req.current_route_id and time_saved >= settings.reroute_min_savings_seconds:
        return RerouteDecision(
            should_reroute=True,
            trigger_reason=(
                f"Faster corridor found: {best_available.name} saves "
                f"~{max(1, round(time_saved / 60.0))} minutes."
            ),
            time_saved_seconds=time_saved,
            new_recommended_route=best_available,
            metadata=metadata,
        )

    # Trigger 4: High-severity new incident directly on active route
    if current_match is not None:
        severe_inc = [
            inc
            for inc in current_match.relevant_incidents
            if inc.severity in (IncidentSeverity.HIGH, IncidentSeverity.CRITICAL) and inc.verified
        ]
        if severe_inc and best_available.route_id != current_match.route_id:
            return RerouteDecision(
                should_reroute=True,
                trigger_reason=f"Severe incident ({severe_inc[0].title}) impacts active route.",
                time_saved_seconds=max(0, time_saved),
                new_recommended_route=best_available,
                metadata=metadata,
            )

    return RerouteDecision(
        should_reroute=False,
        trigger_reason="Current route remains optimal within stability thresholds.",
        time_saved_seconds=max(0, time_saved),
        metadata=metadata,
    )
