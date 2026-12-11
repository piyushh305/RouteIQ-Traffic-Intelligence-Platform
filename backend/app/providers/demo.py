"""Deterministic Demo Mode provider — clearly labelled simulated data when no TomTom key is active."""

from datetime import datetime, timedelta, timezone
import hashlib
import math
from typing import Optional

from app.providers.base import TrafficProvider
from app.routing.geometry import haversine_meters
from app.schemas.common import (
    BoundingBox,
    Coordinate,
    DataProvenance,
    ProvenanceMetadata,
)
from app.schemas.routing import RouteOption, RoutePreference, RouteSectionTraffic
from app.schemas.search import LocationSuggestion
from app.schemas.traffic import (
    CongestionLevel,
    IncidentCategory,
    IncidentSeverity,
    TrafficFlowSegment,
    TrafficIncidentItem,
)
from app.traffic.analyzer import classify_congestion

# Curated metropolitan landmarks so search/autocomplete works realistically out of the box
DEMO_PLACES: list[LocationSuggestion] = [
    LocationSuggestion(
        id="sf-ferry",
        name="Ferry Building, San Francisco",
        freeform_address="1 Ferry Building, Embarcadero, San Francisco, CA 94105",
        category="Landmark",
        municipality="San Francisco",
        country="United States",
        position=Coordinate(lat=37.7955, lon=-122.3937),
        score=1.0,
    ),
    LocationSuggestion(
        id="sf-sfo",
        name="San Francisco International Airport (SFO)",
        freeform_address="San Francisco International Airport, San Bruno, CA 94128",
        category="Airport",
        municipality="San Francisco",
        country="United States",
        position=Coordinate(lat=37.6213, lon=-122.3790),
        score=0.98,
    ),
    LocationSuggestion(
        id="sf-ggb",
        name="Golden Gate Bridge Welcome Center",
        freeform_address="Golden Gate Bridge Toll Plaza, San Francisco, CA 94129",
        category="Landmark",
        municipality="San Francisco",
        country="United States",
        position=Coordinate(lat=37.8077, lon=-122.4750),
        score=0.96,
    ),
    LocationSuggestion(
        id="sf-oakland",
        name="Downtown Oakland City Center",
        freeform_address="14th St & Broadway, Oakland, CA 94612",
        category="City Center",
        municipality="Oakland",
        country="United States",
        position=Coordinate(lat=37.8044, lon=-122.2712),
        score=0.94,
    ),
    LocationSuggestion(
        id="sf-palo-alto",
        name="Palo Alto Caltrain Station",
        freeform_address="95 University Ave, Palo Alto, CA 94301",
        category="Transit",
        municipality="Palo Alto",
        country="United States",
        position=Coordinate(lat=37.4430, lon=-122.1649),
        score=0.93,
    ),
    LocationSuggestion(
        id="sf-mission",
        name="Mission Dolores Park, San Francisco",
        freeform_address="Dolores St & 19th St, San Francisco, CA 94114",
        category="Park",
        municipality="San Francisco",
        country="United States",
        position=Coordinate(lat=37.7596, lon=-122.4269),
        score=0.91,
    ),
    LocationSuggestion(
        id="blr-mg",
        name="MG Road Metro Station, Bengaluru",
        freeform_address="Mahatma Gandhi Road, Ashok Nagar, Bengaluru, KA 560001",
        category="Transit",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9756, lon=77.6066),
        score=0.95,
    ),
    LocationSuggestion(
        id="blr-korm",
        name="Koramangala 4th Block, Bengaluru",
        freeform_address="80 Feet Road, Koramangala 4th Block, Bengaluru, KA 560034",
        category="Neighborhood",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9352, lon=77.6245),
        score=0.93,
    ),
    LocationSuggestion(
        id="blr-wf",
        name="ITPL Whitefield, Bengaluru",
        freeform_address="International Tech Park, Whitefield Main Rd, Bengaluru, KA 560066",
        category="Business Park",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9850, lon=77.7366),
        score=0.92,
    ),
    LocationSuggestion(
        id="nyc-tsq",
        name="Times Square, New York",
        freeform_address="Broadway & 7th Ave, Manhattan, New York, NY 10036",
        category="Landmark",
        municipality="New York",
        country="United States",
        position=Coordinate(lat=40.7580, lon=-73.9855),
        score=0.95,
    ),
    LocationSuggestion(
        id="nyc-jfk",
        name="JFK International Airport, New York",
        freeform_address="John F. Kennedy International Airport, Queens, NY 11430",
        category="Airport",
        municipality="New York",
        country="United States",
        position=Coordinate(lat=40.6413, lon=-73.7781),
        score=0.94,
    ),
    LocationSuggestion(
        id="lon-kx",
        name="King's Cross St. Pancras, London",
        freeform_address="Euston Rd, London N1C 4QP, United Kingdom",
        category="Transit",
        municipality="London",
        country="United Kingdom",
        position=Coordinate(lat=51.5308, lon=-0.1238),
        score=0.92,
    ),
]


def _interpolate_route(
    origin: Coordinate,
    destination: Coordinate,
    lateral_offset_deg: float,
    num_points: int = 18,
    wobble_seed: float = 0.0,
) -> list[Coordinate]:
    """Generate a smooth curved realistic multi-segment route between two coordinates."""
    dlat = destination.lat - origin.lat
    dlon = destination.lon - origin.lon
    length = max(1e-5, math.hypot(dlat, dlon))
    perp_lat = -dlon / length
    perp_lon = dlat / length

    pts: list[Coordinate] = []
    for i in range(num_points):
        t = i / float(num_points - 1)
        # Smooth arch peaking at midpoint, zero at endpoints
        arch = math.sin(math.pi * t) * lateral_offset_deg
        micro = math.sin(3.0 * math.pi * t + wobble_seed) * (abs(lateral_offset_deg) * 0.14)
        lat = origin.lat + dlat * t + perp_lat * (arch + micro)
        lon = origin.lon + dlon * t + perp_lon * (arch + micro)
        pts.append(Coordinate(lat=round(lat, 6), lon=round(lon, 6)))
    return pts


def _polyline_length_meters(coords: list[Coordinate]) -> int:
    total = 0.0
    for i in range(len(coords) - 1):
        total += haversine_meters(coords[i], coords[i + 1])
    return max(100, int(round(total)))


class DemoTrafficProvider(TrafficProvider):
    """Deterministic simulated traffic & routing provider for Demo Mode."""

    def __init__(self) -> None:
        self._scenario_tick = 0

    @property
    def provider_name(self) -> str:
        return "demo"

    def set_simulation_tick(self, tick: int) -> None:
        self._scenario_tick = tick

    def _demo_meta(self) -> ProvenanceMetadata:
        return ProvenanceMetadata(
            mode="demo",
            provenance=DataProvenance.DEMO_SIMULATED,
            is_simulated=True,
            is_stale=False,
            label="Demo Mode — Simulated Data",
            last_refreshed_at=datetime.now(timezone.utc),
            warning="No TomTom API key configured. Displaying deterministic simulated traffic and incidents.",
        )

    async def search_locations(
        self, query: str, limit: int = 7, bias: Coordinate | None = None
    ) -> tuple[list[LocationSuggestion], ProvenanceMetadata]:
        q = query.strip().lower()
        if not q:
            return DEMO_PLACES[:limit], self._demo_meta()

        scored: list[tuple[float, LocationSuggestion]] = []
        for place in DEMO_PLACES:
            hay = f"{place.name} {place.freeform_address} {place.municipality or ''}".lower()
            if q in hay:
                bonus = 1.0 if place.name.lower().startswith(q) else 0.5
                scored.append((place.score + bonus, place))
            else:
                tokens = [tok for tok in q.split() if len(tok) >= 2]
                hits = sum(1 for tok in tokens if tok in hay)
                if hits > 0:
                    scored.append((place.score * 0.6 + hits * 0.2, place))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item[1] for item in scored[:limit]], self._demo_meta()

    async def reverse_geocode(
        self, position: Coordinate
    ) -> tuple[LocationSuggestion | None, ProvenanceMetadata]:
        nearest = min(
            DEMO_PLACES,
            key=lambda p: haversine_meters(position, p.position) if p.position else float("inf"),
        )
        dist = haversine_meters(position, nearest.position) if nearest.position else float("inf")
        if dist < 25_000:
            name = f"Near {nearest.name}"
            addr = f"Simulated Location near {nearest.freeform_address}"
        else:
            name = f"Selected Point ({position.lat:.4f}, {position.lon:.4f})"
            addr = f"Lat {position.lat:.5f}, Lon {position.lon:.5f} (Simulated)"

        return (
            LocationSuggestion(
                id=f"demo-rgeo-{position.lat:.4f}-{position.lon:.4f}",
                name=name,
                freeform_address=addr,
                category="Coordinate",
                position=position,
                score=1.0,
            ),
            self._demo_meta(),
        )

    async def calculate_routes(
        self,
        origin: Coordinate,
        destination: Coordinate,
        preference: RoutePreference,
        max_alternatives: int = 3,
        avoid_tolls: bool = False,
    ) -> tuple[list[RouteOption], ProvenanceMetadata]:
        straight_m = haversine_meters(origin, destination)
        scale_deg = max(0.008, min(0.045, straight_m / 450_000.0))
        now = datetime.now(timezone.utc)

        # Deterministic 3+1 realistic corridor geometries:
        # 1) Direct Express (simulated road closure on one midpoint segment so rerouting activates!)
        # 2) Interstate / Bypass Corridor (fast, clear/moderate, recommended!)
        # 3) Arterial / Boulevard Route (slightly shorter distance than bypass, moderate delay)
        # 4) Scenic Coastal / Outer Loop (longer distance, clear traffic)
        specs = [
            {
                "id": "demo-route-express",
                "name": "US-101 / Central Expressway (Direct)",
                "offset": -0.15 * scale_deg,
                "wobble": 0.4,
                "free_speed_kmh": 72.0,
                "delay_factor": 0.58,
                "has_closure": True,
                "cong": CongestionLevel.CLOSED,
            },
            {
                "id": "demo-route-bypass",
                "name": "I-280 / Parallel Bypass Corridor",
                "offset": 0.85 * scale_deg,
                "wobble": 1.2,
                "free_speed_kmh": 78.0,
                "delay_factor": 0.08,
                "has_closure": False,
                "cong": CongestionLevel.CLEAR,
            },
            {
                "id": "demo-route-arterial",
                "name": "El Camino / Urban Arterial",
                "offset": 0.35 * scale_deg,
                "wobble": 2.1,
                "free_speed_kmh": 54.0,
                "delay_factor": 0.24,
                "has_closure": False,
                "cong": CongestionLevel.MODERATE,
            },
            {
                "id": "demo-route-outer",
                "name": "Bayshore / Outer Loop",
                "offset": -0.95 * scale_deg,
                "wobble": 2.9,
                "free_speed_kmh": 65.0,
                "delay_factor": 0.14,
                "has_closure": False,
                "cong": CongestionLevel.MODERATE,
            },
        ]

        limit = max(1, min(len(specs), max_alternatives + 1))
        routes: list[RouteOption] = []

        for spec in specs[:limit]:
            coords = _interpolate_route(
                origin,
                destination,
                lateral_offset_deg=float(spec["offset"]),
                num_points=18,
                wobble_seed=float(spec["wobble"]),
            )
            dist_m = _polyline_length_meters(coords)
            # Apply realistic road tortuosity multiplier over straight interpolated path
            road_dist_m = int(round(dist_m * 1.12))
            free_speed_ms = float(spec["free_speed_kmh"]) / 3.6
            free_time_sec = max(120, int(round(road_dist_m / free_speed_ms)))
            delay_sec = int(round(free_time_sec * float(spec["delay_factor"])))
            if avoid_tolls and spec["id"] == "demo-route-outer":
                road_dist_m = int(road_dist_m * 1.08)
                free_time_sec = int(free_time_sec * 1.08)

            travel_sec = free_time_sec + delay_sec
            is_closed = bool(spec["has_closure"])

            sections = [
                RouteSectionTraffic(
                    start_point_index=0,
                    end_point_index=6,
                    congestion_level=CongestionLevel.CLEAR if not is_closed else CongestionLevel.MODERATE,
                    delay_seconds=int(delay_sec * 0.15),
                    speed_kmh=float(spec["free_speed_kmh"]) * 0.9,
                    is_closure=False,
                ),
                RouteSectionTraffic(
                    start_point_index=6,
                    end_point_index=12,
                    congestion_level=CongestionLevel.CLOSED if is_closed else spec["cong"],  # type: ignore[arg-type]
                    delay_seconds=int(delay_sec * 0.65),
                    speed_kmh=0.0 if is_closed else float(spec["free_speed_kmh"]) * (1.0 - float(spec["delay_factor"])),
                    is_closure=is_closed,
                ),
                RouteSectionTraffic(
                    start_point_index=12,
                    end_point_index=len(coords) - 1,
                    congestion_level=CongestionLevel.MODERATE if delay_sec > 180 else CongestionLevel.CLEAR,
                    delay_seconds=int(delay_sec * 0.20),
                    speed_kmh=float(spec["free_speed_kmh"]) * 0.82,
                    is_closure=False,
                ),
            ]

            routes.append(
                RouteOption(
                    route_id=str(spec["id"]),
                    name=str(spec["name"]),
                    distance_meters=road_dist_m,
                    travel_time_seconds=travel_sec,
                    traffic_delay_seconds=delay_sec,
                    departure_time=now,
                    arrival_time=now + timedelta(seconds=travel_sec),
                    congestion_level=spec["cong"],  # type: ignore[arg-type]
                    data_confidence=0.90,
                    recommendation_reason="Simulated corridor candidate",
                    coordinates=coords,
                    traffic_sections=sections,
                    has_confirmed_closure=is_closed,
                )
            )

        return routes, self._demo_meta()

    async def get_traffic_flow(
        self, points: list[Coordinate]
    ) -> tuple[list[TrafficFlowSegment], ProvenanceMetadata]:
        if not points:
            points = [
                Coordinate(lat=37.768, lon=-122.405),
                Coordinate(lat=37.721, lon=-122.438),
                Coordinate(lat=37.685, lon=-122.401),
                Coordinate(lat=37.648, lon=-122.392),
            ]

        now = datetime.now(timezone.utc)
        segments: list[TrafficFlowSegment] = []
        profiles = [
            ("US-101 Central Corridor", "FRC0", 0.0, 90.0, True, 0.96),
            ("I-280 Junipero Serra Fwy", "FRC0", 84.0, 95.0, False, 0.94),
            ("El Camino Real Arterial", "FRC2", 34.0, 55.0, False, 0.89),
            ("Bayshore Blvd Express", "FRC1", 46.0, 65.0, False, 0.91),
            ("Market / Embarcadero Connector", "FRC3", 21.0, 45.0, False, 0.87),
            ("Airport Access Viaduct", "FRC1", 58.0, 70.0, False, 0.93),
        ]

        for idx, pt in enumerate(points[:6]):
            name, frc, curr_sp, free_sp, closed, conf = profiles[idx % len(profiles)]
            # Deterministic small variation by coordinate hash + tick
            seed_val = int(hashlib.md5(f"{pt.lat:.3f},{pt.lon:.3f},{self._scenario_tick}".encode()).hexdigest()[:6], 16)
            if not closed:
                curr_sp = max(10.0, min(free_sp, curr_sp + ((seed_val % 11) - 5)))
            cong, ratio = classify_congestion(curr_sp, free_sp, road_closure=closed)
            free_tt = int(round(1200.0 / (free_sp / 3.6)))
            curr_tt = free_tt * 4 if closed else int(round(1200.0 / (max(5.0, curr_sp) / 3.6)))
            delay = max(0, curr_tt - free_tt)

            seg_coords = [
                Coordinate(lat=round(pt.lat - 0.004, 5), lon=round(pt.lon - 0.004, 5)),
                pt,
                Coordinate(lat=round(pt.lat + 0.004, 5), lon=round(pt.lon + 0.004, 5)),
            ]

            segments.append(
                TrafficFlowSegment(
                    segment_id=f"demo-seg-{idx + 1}",
                    road_name=name,
                    frc=frc,
                    current_speed_kmh=curr_sp,
                    free_flow_speed_kmh=free_sp,
                    speed_ratio=ratio,
                    current_travel_time_sec=curr_tt,
                    free_flow_travel_time_sec=free_tt,
                    delay_seconds=delay,
                    confidence=conf,
                    road_closure=closed,
                    congestion_level=cong,
                    coordinates=seg_coords,
                    provenance=DataProvenance.DEMO_SIMULATED,
                    observed_at=now,
                )
            )
        return segments, self._demo_meta()

    async def get_traffic_incidents(
        self, bbox: BoundingBox
    ) -> tuple[list[TrafficIncidentItem], ProvenanceMetadata]:
        now = datetime.now(timezone.utc)
        c_lat = (bbox.min_lat + bbox.max_lat) / 2.0
        c_lon = (bbox.min_lon + bbox.max_lon) / 2.0
        dlat = max(0.02, bbox.max_lat - bbox.min_lat)
        dlon = max(0.02, bbox.max_lon - bbox.min_lon)

        # Place realistic incidents directly across the queried viewport / route corridor
        # Incident 1 sits directly on the Demo Direct Express path so closure detection fires!
        p1 = Coordinate(lat=round(c_lat - 0.03 * dlat, 6), lon=round(c_lon + 0.04 * dlon, 6))
        # Calculate exact midpoint offset matching demo-route-express (-0.15 * scale)
        # Plus a nearby arterial construction and an off-route accident to test proximity filtering!
        incidents = [
            TrafficIncidentItem(
                id="demo-inc-closure-1",
                category=IncidentCategory.ROAD_CLOSURE,
                severity=IncidentSeverity.CRITICAL,
                title="Confirmed Road Closure — Central Expressway (Simulated)",
                description="All southbound lanes closed due to emergency utility repair. Detour via Parallel Bypass Corridor.",
                road_name="US-101 / Central Expressway",
                from_location="Exit 429B",
                to_location="Exit 426",
                delay_seconds=1080,
                is_road_closure=True,
                position=p1,
                geometry_points=[
                    p1,
                    Coordinate(lat=round(p1.lat - 0.003, 6), lon=round(p1.lon + 0.002, 6)),
                ],
                start_time=now - timedelta(minutes=40),
                end_time=now + timedelta(hours=2),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.97,
                verified=True,
                source_name="Demo Mode — Simulated Incident Feed",
            ),
            TrafficIncidentItem(
                id="demo-inc-construction-2",
                category=IncidentCategory.CONSTRUCTION,
                severity=IncidentSeverity.MODERATE,
                title="Road Construction & Lane Shift — Urban Arterial (Simulated)",
                description="Right lane closed for resurfacing; expect 4–6 minute slowdown.",
                road_name="El Camino / Urban Arterial",
                from_location="19th Ave",
                to_location="28th Ave",
                delay_seconds=320,
                is_road_closure=False,
                position=Coordinate(
                    lat=round(c_lat + 0.10 * dlat, 6),
                    lon=round(c_lon - 0.08 * dlon, 6),
                ),
                geometry_points=[
                    Coordinate(
                        lat=round(c_lat + 0.10 * dlat, 6),
                        lon=round(c_lon - 0.08 * dlon, 6),
                    )
                ],
                start_time=now - timedelta(hours=3),
                end_time=now + timedelta(hours=5),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.91,
                verified=True,
                source_name="Demo Mode — Simulated Incident Feed",
            ),
            TrafficIncidentItem(
                id="demo-inc-accident-3",
                category=IncidentCategory.ACCIDENT,
                severity=IncidentSeverity.HIGH,
                title="Multi-Vehicle Collision — Off-Corridor Side Street (Simulated)",
                description="Emergency responders on scene; localized backup away from main bypass.",
                road_name="Oakridge Connector",
                from_location="3rd St",
                to_location="7th St",
                delay_seconds=540,
                is_road_closure=False,
                position=Coordinate(
                    lat=round(bbox.min_lat + 0.15 * dlat, 6),
                    lon=round(bbox.max_lon - 0.12 * dlon, 6),
                ),
                geometry_points=[
                    Coordinate(
                        lat=round(bbox.min_lat + 0.15 * dlat, 6),
                        lon=round(bbox.max_lon - 0.12 * dlon, 6),
                    )
                ],
                start_time=now - timedelta(minutes=18),
                end_time=now + timedelta(minutes=45),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.88,
                verified=True,
                source_name="Demo Mode — Simulated Incident Feed",
            ),
            TrafficIncidentItem(
                id="demo-inc-weather-4",
                category=IncidentCategory.WEATHER,
                severity=IncidentSeverity.LOW,
                title="Coastal Fog Advisory — Reduced Visibility (Simulated)",
                description="Patchy dense fog reported along coastal bridge approaches.",
                road_name="Outer Loop / Coastal Approach",
                delay_seconds=150,
                is_road_closure=False,
                position=Coordinate(
                    lat=round(bbox.max_lat - 0.18 * dlat, 6),
                    lon=round(bbox.min_lon + 0.18 * dlon, 6),
                ),
                geometry_points=[
                    Coordinate(
                        lat=round(bbox.max_lat - 0.18 * dlat, 6),
                        lon=round(bbox.min_lon + 0.18 * dlon, 6),
                    )
                ],
                start_time=now - timedelta(hours=1),
                end_time=now + timedelta(hours=3),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.84,
                verified=True,
                source_name="Demo Mode — Simulated Weather Feed",
            ),
        ]
        return incidents, self._demo_meta()
