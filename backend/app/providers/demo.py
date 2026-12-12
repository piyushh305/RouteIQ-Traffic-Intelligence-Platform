"""Deterministic Demo Mode provider — India-focused simulated data when no TomTom key is active."""

from datetime import datetime, timedelta, timezone
import hashlib
import math

from app.providers.base import TrafficProvider
from app.routing.geometry import haversine_meters
from app.schemas.common import (
    BoundingBox,
    Coordinate,
    DataProvenance,
    ProvenanceMetadata,
)
from app.schemas.routing import (
    RouteInstruction,
    RouteOption,
    RoutePreference,
    RouteSectionTraffic,
)
from app.schemas.search import LocationSuggestion
from app.schemas.traffic import (
    CongestionLevel,
    IncidentCategory,
    IncidentSeverity,
    TrafficFlowSegment,
    TrafficIncidentItem,
)
from app.traffic.analyzer import classify_congestion

# Curated Indian metropolitan landmarks so search/autocomplete works out of the box in Demo Mode
DEMO_PLACES: list[LocationSuggestion] = [
    LocationSuggestion(
        id="blr-mg",
        name="MG Road Metro Station, Bengaluru",
        freeform_address="Mahatma Gandhi Road, Ashok Nagar, Bengaluru, Karnataka 560001",
        category="Metro Station",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9756, lon=77.6066),
        score=1.0,
    ),
    LocationSuggestion(
        id="blr-wf",
        name="ITPL Whitefield, Bengaluru",
        freeform_address="International Tech Park, Whitefield Main Rd, Bengaluru, Karnataka 560066",
        category="IT Park",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9850, lon=77.7366),
        score=0.98,
    ),
    LocationSuggestion(
        id="blr-korm",
        name="Koramangala 4th Block, Bengaluru",
        freeform_address="80 Feet Road, Koramangala 4th Block, Bengaluru, Karnataka 560034",
        category="Neighborhood",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.9352, lon=77.6245),
        score=0.96,
    ),
    LocationSuggestion(
        id="blr-ecity",
        name="Electronic City Phase 1, Bengaluru",
        freeform_address="Hosur Rd, Electronic City Phase 1, Bengaluru, Karnataka 560100",
        category="Business Hub",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=12.8452, lon=77.6602),
        score=0.95,
    ),
    LocationSuggestion(
        id="blr-kia",
        name="Kempegowda International Airport (BLR)",
        freeform_address="KIAL Rd, Devanahalli, Bengaluru, Karnataka 560300",
        category="Airport",
        municipality="Bengaluru",
        country="India",
        position=Coordinate(lat=13.1986, lon=77.7066),
        score=0.97,
    ),
    LocationSuggestion(
        id="del-cp",
        name="Connaught Place, New Delhi",
        freeform_address="Rajiv Chowk, Connaught Place, New Delhi, Delhi 110001",
        category="City Center",
        municipality="New Delhi",
        country="India",
        position=Coordinate(lat=28.6315, lon=77.2167),
        score=0.97,
    ),
    LocationSuggestion(
        id="del-igi",
        name="Indira Gandhi International Airport (DEL)",
        freeform_address="Terminal 3, IGI Airport, New Delhi, Delhi 110037",
        category="Airport",
        municipality="New Delhi",
        country="India",
        position=Coordinate(lat=28.5562, lon=77.1000),
        score=0.96,
    ),
    LocationSuggestion(
        id="ggn-cyber",
        name="DLF Cyber City, Gurugram",
        freeform_address="DLF Phase 2, Sector 24, Gurugram, Haryana 122002",
        category="Business Hub",
        municipality="Gurugram",
        country="India",
        position=Coordinate(lat=28.4950, lon=77.0895),
        score=0.95,
    ),
    LocationSuggestion(
        id="mum-csmt",
        name="CSMT Railway Terminus, Mumbai",
        freeform_address="Chhatrapati Shivaji Maharaj Terminus, Fort, Mumbai, Maharashtra 400001",
        category="Transit",
        municipality="Mumbai",
        country="India",
        position=Coordinate(lat=18.9398, lon=72.8355),
        score=0.96,
    ),
    LocationSuggestion(
        id="mum-bkc",
        name="Bandra-Kurla Complex (BKC), Mumbai",
        freeform_address="G Block, Bandra Kurla Complex, Bandra East, Mumbai, Maharashtra 400051",
        category="Business Hub",
        municipality="Mumbai",
        country="India",
        position=Coordinate(lat=19.0653, lon=72.8673),
        score=0.96,
    ),
    LocationSuggestion(
        id="hyd-hitec",
        name="HITEC City, Hyderabad",
        freeform_address="Cyber Towers, Madhapur, Hyderabad, Telangana 500081",
        category="IT Park",
        municipality="Hyderabad",
        country="India",
        position=Coordinate(lat=17.4504, lon=78.3812),
        score=0.94,
    ),
    LocationSuggestion(
        id="hyd-rgia",
        name="Rajiv Gandhi International Airport (HYD)",
        freeform_address="Shamshabad, Hyderabad, Telangana 500409",
        category="Airport",
        municipality="Hyderabad",
        country="India",
        position=Coordinate(lat=17.2403, lon=78.4294),
        score=0.93,
    ),
    LocationSuggestion(
        id="chn-central",
        name="Chennai Central Railway Station",
        freeform_address="Kannappar Thidal, Periyamet, Chennai, Tamil Nadu 600003",
        category="Transit",
        municipality="Chennai",
        country="India",
        position=Coordinate(lat=13.0827, lon=80.2755),
        score=0.92,
    ),
    LocationSuggestion(
        id="pun-hinjewadi",
        name="Hinjewadi Rajiv Gandhi Infotech Park, Pune",
        freeform_address="Phase 1, Hinjewadi, Pune, Maharashtra 411057",
        category="IT Park",
        municipality="Pune",
        country="India",
        position=Coordinate(lat=18.5913, lon=73.7389),
        score=0.91,
    ),
]


def _interpolate_route(
    origin: Coordinate,
    destination: Coordinate,
    lateral_offset_deg: float,
    num_points: int = 18,
    wobble_seed: float = 0.0,
) -> list[Coordinate]:
    """Generate a smooth curved multi-segment route between two coordinates."""
    dlat = destination.lat - origin.lat
    dlon = destination.lon - origin.lon
    length = max(1e-5, math.hypot(dlat, dlon))
    perp_lat = -dlon / length
    perp_lon = dlat / length

    pts: list[Coordinate] = []
    for i in range(num_points):
        t = i / float(num_points - 1)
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
    """Deterministic India-focused simulated traffic & routing provider for Demo Mode."""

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
            warning="No TomTom API key configured. Displaying deterministic simulated Indian traffic and incidents.",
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

        specs = [
            {
                "id": "demo-route-express",
                "name": "Outer Ring Road / Main Expressway (Direct)",
                "offset": -0.15 * scale_deg,
                "wobble": 0.4,
                "free_speed_kmh": 65.0,
                "delay_factor": 0.65,
                "has_closure": True,
                "cong": CongestionLevel.CLOSED,
            },
            {
                "id": "demo-route-bypass",
                "name": "NH-44 / Elevated Bypass Corridor",
                "offset": 0.85 * scale_deg,
                "wobble": 1.2,
                "free_speed_kmh": 72.0,
                "delay_factor": 0.12,
                "has_closure": False,
                "cong": CongestionLevel.CLEAR,
            },
            {
                "id": "demo-route-arterial",
                "name": "Old Airport / Inner Arterial Marg",
                "offset": 0.35 * scale_deg,
                "wobble": 2.1,
                "free_speed_kmh": 44.0,
                "delay_factor": 0.32,
                "has_closure": False,
                "cong": CongestionLevel.MODERATE,
            },
            {
                "id": "demo-route-outer",
                "name": "Peripheral Ring / Metro Corridor",
                "offset": -0.95 * scale_deg,
                "wobble": 2.9,
                "free_speed_kmh": 56.0,
                "delay_factor": 0.18,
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
            road_dist_m = int(round(dist_m * 1.15))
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

            corridor_label = str(spec["name"]).split("(")[0].strip()
            instructions = [
                RouteInstruction(
                    index=0,
                    maneuver="DEPART",
                    message=f"Head toward {corridor_label}",
                    street=corridor_label,
                    route_offset_meters=0,
                    travel_time_seconds=0,
                    point=coords[0],
                ),
                RouteInstruction(
                    index=1,
                    maneuver="TURN_RIGHT" if float(spec["offset"]) >= 0 else "TURN_LEFT",
                    message=f"Merge onto {corridor_label}",
                    street=corridor_label,
                    route_offset_meters=int(round(road_dist_m * 0.22)),
                    travel_time_seconds=int(round(travel_sec * 0.20)),
                    point=coords[4],
                ),
                RouteInstruction(
                    index=2,
                    maneuver="KEEP_LEFT" if float(spec["offset"]) >= 0 else "KEEP_RIGHT",
                    message=f"Continue straight along {corridor_label} flyover",
                    street=corridor_label,
                    route_offset_meters=int(round(road_dist_m * 0.52)),
                    travel_time_seconds=int(round(travel_sec * 0.50)),
                    point=coords[9],
                ),
                RouteInstruction(
                    index=3,
                    maneuver="TURN_LEFT" if float(spec["offset"]) >= 0 else "TURN_RIGHT",
                    message="Take exit toward destination approach road",
                    street="Destination Approach Rd",
                    route_offset_meters=int(round(road_dist_m * 0.80)),
                    travel_time_seconds=int(round(travel_sec * 0.80)),
                    point=coords[13],
                ),
                RouteInstruction(
                    index=4,
                    maneuver="ARRIVE",
                    message="You have arrived at your destination",
                    street=None,
                    route_offset_meters=road_dist_m,
                    travel_time_seconds=travel_sec,
                    point=coords[-1],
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
                    recommendation_reason="Simulated Indian corridor candidate",
                    coordinates=coords,
                    traffic_sections=sections,
                    instructions=instructions,
                    has_confirmed_closure=is_closed,
                )
            )

        return routes, self._demo_meta()

    async def get_traffic_flow(
        self, points: list[Coordinate]
    ) -> tuple[list[TrafficFlowSegment], ProvenanceMetadata]:
        if not points:
            points = [
                Coordinate(lat=12.9756, lon=77.6066),
                Coordinate(lat=12.9592, lon=77.6480),
                Coordinate(lat=12.9569, lon=77.7011),
                Coordinate(lat=12.9850, lon=77.7366),
            ]

        now = datetime.now(timezone.utc)
        segments: list[TrafficFlowSegment] = []
        profiles = [
            ("Outer Ring Road (ORR)", "FRC0", 0.0, 75.0, True, 0.96),
            ("NH-44 Elevated Expressway", "FRC0", 66.0, 80.0, False, 0.94),
            ("Old Airport Arterial Road", "FRC2", 26.0, 48.0, False, 0.89),
            ("Whitefield Main Road", "FRC1", 36.0, 55.0, False, 0.91),
            ("MG Road / Indiranagar Link", "FRC3", 19.0, 40.0, False, 0.87),
            ("Airport Access Flyover", "FRC1", 52.0, 65.0, False, 0.93),
        ]

        for idx, pt in enumerate(points[:6]):
            name, frc, curr_sp, free_sp, closed, conf = profiles[idx % len(profiles)]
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

        p1 = Coordinate(lat=round(c_lat - 0.03 * dlat, 6), lon=round(c_lon + 0.04 * dlon, 6))
        incidents = [
            TrafficIncidentItem(
                id="demo-inc-closure-1",
                category=IncidentCategory.ROAD_CLOSURE,
                severity=IncidentSeverity.CRITICAL,
                title="Confirmed Road Closure — Outer Ring Road Flyover (Simulated)",
                description="Main carriageway closed for emergency flyover girder work. Divert via NH-44 Bypass.",
                road_name="Outer Ring Road (ORR)",
                from_location="Silk Board Junction",
                to_location="Marathahalli Bridge",
                delay_seconds=1260,
                is_road_closure=True,
                position=p1,
                geometry_points=[
                    p1,
                    Coordinate(lat=round(p1.lat - 0.003, 6), lon=round(p1.lon + 0.002, 6)),
                ],
                start_time=now - timedelta(minutes=45),
                end_time=now + timedelta(hours=3),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.97,
                verified=True,
                source_name="Demo Mode — Simulated Traffic Police Feed",
            ),
            TrafficIncidentItem(
                id="demo-inc-construction-2",
                category=IncidentCategory.CONSTRUCTION,
                severity=IncidentSeverity.MODERATE,
                title="Metro Phase-2 Barricading — Arterial Marg (Simulated)",
                description="One lane barricaded near junction for Metro pillar work; expect 6–8 minute slowdown.",
                road_name="Old Airport / Inner Arterial Marg",
                from_location="Domlur Flyover",
                to_location="HAL Junction",
                delay_seconds=420,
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
                end_time=now + timedelta(hours=6),
                provenance=DataProvenance.DEMO_SIMULATED,
                confidence=0.91,
                verified=True,
                source_name="Demo Mode — Simulated Traffic Police Feed",
            ),
            TrafficIncidentItem(
                id="demo-inc-accident-3",
                category=IncidentCategory.ACCIDENT,
                severity=IncidentSeverity.HIGH,
                title="Heavy Vehicle Breakdown — Off-Corridor Crossroad (Simulated)",
                description="Breakdown vehicle causing localized queue on service lane away from main bypass.",
                road_name="100 Feet Link Rd",
                from_location="2nd Cross",
                to_location="4th Main",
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
                severity=IncidentSeverity.MODERATE,
                title="Waterlogging Alert — Underpass Approach (Simulated)",
                description="Slow traffic due to rainwater accumulation near railway underpass.",
                road_name="Peripheral Ring Approach",
                delay_seconds=240,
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
                source_name="Demo Mode — Simulated Civic Feed",
            ),
        ]
        return incidents, self._demo_meta()
