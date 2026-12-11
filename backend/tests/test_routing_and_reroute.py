"""Tests for route ranking, closure exclusion, proximity filtering, rerouting, and NetworkX graph."""

from datetime import datetime, timedelta, timezone

from app.core.config import Settings
from app.routing.graph_router import road_network_graph
from app.routing.ranker import evaluate_reroute, rank_routes
from app.schemas.common import Coordinate, DataProvenance, ProvenanceMetadata
from app.schemas.routing import RerouteCheckRequest, RouteOption, RoutePreference
from app.schemas.traffic import (
    CongestionLevel,
    IncidentCategory,
    IncidentSeverity,
    TrafficIncidentItem,
)


def _meta() -> ProvenanceMetadata:
    return ProvenanceMetadata(
        mode="demo",
        provenance=DataProvenance.DEMO_SIMULATED,
        is_simulated=True,
        label="Demo",
    )


def _make_route(rid: str, name: str, coords: list[Coordinate], time_s: int, dist_m: int, delay_s: int) -> RouteOption:
    now = datetime.now(timezone.utc)
    return RouteOption(
        route_id=rid,
        name=name,
        distance_meters=dist_m,
        travel_time_seconds=time_s,
        traffic_delay_seconds=delay_s,
        departure_time=now,
        arrival_time=now + timedelta(seconds=time_s),
        congestion_level=CongestionLevel.MODERATE if delay_s > 60 else CongestionLevel.CLEAR,
        coordinates=coords,
    )


def test_closure_excluded_and_off_corridor_incident_ignored():
    r_blocked = _make_route(
        "r1",
        "Expressway",
        [Coordinate(lat=37.79, lon=-122.40), Coordinate(lat=37.70, lon=-122.40), Coordinate(lat=37.62, lon=-122.40)],
        time_s=900,
        dist_m=18000,
        delay_s=300,
    )
    r_clear = _make_route(
        "r2",
        "Bypass",
        [Coordinate(lat=37.79, lon=-122.45), Coordinate(lat=37.70, lon=-122.45), Coordinate(lat=37.62, lon=-122.45)],
        time_s=1100,
        dist_m=21000,
        delay_s=40,
    )

    closure = TrafficIncidentItem(
        id="inc-close",
        category=IncidentCategory.ROAD_CLOSURE,
        severity=IncidentSeverity.CRITICAL,
        title="Confirmed Closure",
        description="Road closed",
        road_name="Expressway",
        is_road_closure=True,
        position=Coordinate(lat=37.70, lon=-122.40),
        provenance=DataProvenance.LIVE_VERIFIED,
        verified=True,
    )
    # Off-corridor incident 1.5km east of Bypass (should NOT attach to r_clear)
    off_corridor = TrafficIncidentItem(
        id="inc-off",
        category=IncidentCategory.ACCIDENT,
        severity=IncidentSeverity.HIGH,
        title="Side Street Crash",
        description="Localized backup",
        is_road_closure=False,
        position=Coordinate(lat=37.70, lon=-122.425),
        provenance=DataProvenance.LIVE_VERIFIED,
        verified=True,
    )

    ranked, rec_id = rank_routes([r_blocked, r_clear], RoutePreference.FASTEST, [closure, off_corridor], [])
    assert rec_id == "r2"
    assert ranked[0].route_id == "r2"
    assert ranked[0].is_available is True
    assert len(ranked[0].relevant_incidents) == 0
    assert ranked[1].has_confirmed_closure is True
    assert ranked[1].is_available is False
    assert "avoids a confirmed road closure" in ranked[0].recommendation_reason


def test_reroute_cooldown_prevents_oscillation():
    settings = Settings(reroute_cooldown_seconds=120, reroute_min_savings_seconds=120)
    r_fast = _make_route(
        "r-fast",
        "Fast Bypass",
        [Coordinate(lat=37.79, lon=-122.45), Coordinate(lat=37.62, lon=-122.45)],
        time_s=900,
        dist_m=20000,
        delay_s=30,
    )
    r_fast.is_available = True
    r_fast.is_recommended = True

    req_during_cooldown = RerouteCheckRequest(
        current_route_id="r-old",
        current_travel_time_seconds=1500,
        origin=Coordinate(lat=37.79, lon=-122.45),
        destination=Coordinate(lat=37.62, lon=-122.45),
        last_reroute_at=datetime.now(timezone.utc) - timedelta(seconds=30),
    )
    decision = evaluate_reroute(req_during_cooldown, [r_fast], _meta(), settings)
    assert decision.should_reroute is False
    assert decision.cooldown_active is True

    req_after_cooldown = RerouteCheckRequest(
        current_route_id="r-old",
        current_travel_time_seconds=1500,
        origin=Coordinate(lat=37.79, lon=-122.45),
        destination=Coordinate(lat=37.62, lon=-122.45),
        last_reroute_at=datetime.now(timezone.utc) - timedelta(seconds=200),
    )
    decision2 = evaluate_reroute(req_after_cooldown, [r_fast], _meta(), settings)
    assert decision2.should_reroute is True
    assert decision2.time_saved_seconds == 600


def test_custom_networkx_graph_routing_avoids_closed_edge():
    res = road_network_graph.shortest_path("ferry_building", "sfo_airport", algorithm="astar")
    assert res.path_nodes[0] == "ferry_building"
    assert res.path_nodes[-1] == "sfo_airport"
    # Closed US-101 Southbound edge potrero_101->cesar_chavez_101 must never be traversed
    edge_ids = [e["edge_id"] for e in res.edges_traversed]
    assert "potrero_101->cesar_chavez_101" not in edge_ids
    assert res.total_distance_meters > 0
