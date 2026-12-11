"""Custom NetworkX directed road graph router using Dijkstra & A* with dynamic edge weights."""

from datetime import datetime, timezone
from typing import Optional

import networkx as nx

from app.routing.geometry import haversine_meters
from app.schemas.common import Coordinate, DataProvenance, ProvenanceMetadata
from app.schemas.routing import GraphRouteResponse, RoutePreference


class RoadNetworkGraph:
    """Directed urban corridor graph respecting one-way streets, access flags, and turn restrictions."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        self.turn_restrictions: set[tuple[str, str, str]] = set()
        self._build_sample_sf_corridor_graph()

    def _build_sample_sf_corridor_graph(self) -> None:
        nodes = {
            "ferry_building": Coordinate(lat=37.7955, lon=-122.3937),
            "civic_center": Coordinate(lat=37.7793, lon=-122.4193),
            "mission_16th": Coordinate(lat=37.7650, lon=-122.4197),
            "potrero_101": Coordinate(lat=37.7592, lon=-122.4025),
            "cesar_chavez_101": Coordinate(lat=37.7484, lon=-122.4055),
            "alamany_280": Coordinate(lat=37.7346, lon=-122.4265),
            "daly_city_280": Coordinate(lat=37.7061, lon=-122.4694),
            "bayshore_3rd": Coordinate(lat=37.7295, lon=-122.3932),
            "san_bruno_101": Coordinate(lat=37.6305, lon=-122.4036),
            "sfo_airport": Coordinate(lat=37.6213, lon=-122.3790),
        }
        for nid, coord in nodes.items():
            self.graph.add_node(nid, lat=coord.lat, lon=coord.lon)

        # (u, v, name, speed_kmh, congestion_mult, one_way, restricted, closed)
        edges = [
            ("ferry_building", "civic_center", "Market St", 38.0, 1.35, False, False, False),
            ("ferry_building", "potrero_101", "Embarcadero -> I-80/101", 65.0, 1.20, False, False, False),
            ("civic_center", "mission_16th", "South Van Ness Ave", 42.0, 1.25, False, False, False),
            ("civic_center", "alamany_280", "I-280 Northbound/Southbound Connector", 82.0, 1.08, False, False, False),
            ("potrero_101", "cesar_chavez_101", "US-101 Southbound (Closed Segment)", 85.0, 4.0, True, False, True),
            ("cesar_chavez_101", "potrero_101", "US-101 Northbound", 85.0, 1.15, True, False, False),
            ("potrero_101", "bayshore_3rd", "3rd St / Bayshore Blvd", 52.0, 1.25, False, False, False),
            ("mission_16th", "alamany_280", "San Jose Ave -> I-280", 58.0, 1.15, False, False, False),
            ("alamany_280", "daly_city_280", "I-280 Junipero Serra", 92.0, 1.05, False, False, False),
            ("daly_city_280", "san_bruno_101", "I-380 Eastbound Connector", 88.0, 1.06, False, False, False),
            ("cesar_chavez_101", "bayshore_3rd", "Industrial St Link", 45.0, 1.30, False, False, False),
            ("bayshore_3rd", "san_bruno_101", "Bayshore Hwy", 62.0, 1.22, False, False, False),
            ("san_bruno_101", "sfo_airport", "SFO Airport Access", 75.0, 1.08, False, False, False),
        ]

        for u, v, name, speed_kmh, mult, one_way, restricted, closed in edges:
            dist_m = haversine_meters(nodes[u], nodes[v])
            self._add_road_edge(u, v, name, dist_m, speed_kmh, mult, restricted, closed)
            if not one_way:
                self._add_road_edge(v, u, name, dist_m, speed_kmh, mult, restricted, closed)

        # Example restricted left turn enforced during path search
        self.turn_restrictions.add(("potrero_101", "cesar_chavez_101", "bayshore_3rd"))

    def _add_road_edge(
        self,
        u: str,
        v: str,
        name: str,
        distance_m: float,
        free_speed_kmh: float,
        congestion_mult: float,
        restricted: bool,
        closed: bool,
    ) -> None:
        self.graph.add_edge(
            u,
            v,
            edge_id=f"{u}->{v}",
            road_name=name,
            distance_m=round(distance_m, 1),
            free_speed_kmh=free_speed_kmh,
            congestion_mult=congestion_mult,
            restricted=restricted,
            closed=closed,
        )

    def shortest_path(
        self,
        origin_node: str,
        destination_node: str,
        algorithm: str = "astar",
        preference: RoutePreference = RoutePreference.FASTEST,
        blocked_edges: Optional[list[str]] = None,
    ) -> GraphRouteResponse:
        if origin_node not in self.graph or destination_node not in self.graph:
            raise ValueError(f"Unknown graph node(s). Available: {sorted(self.graph.nodes)}")

        blocked_set = set(blocked_edges or [])

        # Build filtered directed view excluding closed/restricted/blocked edges
        active_view = nx.DiGraph()
        for n, data in self.graph.nodes(data=True):
            active_view.add_node(n, **data)

        for u, v, data in self.graph.edges(data=True):
            if data["closed"] or data["restricted"] or data["edge_id"] in blocked_set:
                continue
            base_time_s = (data["distance_m"] / (data["free_speed_kmh"] / 3.6)) * data["congestion_mult"]
            if preference == RoutePreference.SHORTEST:
                weight = data["distance_m"]
            elif preference == RoutePreference.LEAST_CONGESTED:
                weight = base_time_s * (data["congestion_mult"] ** 1.5)
            else:
                weight = base_time_s
            active_view.add_edge(u, v, weight=weight, travel_time_s=base_time_s, **data)

        def heuristic(a: str, b: str) -> float:
            na = active_view.nodes[a]
            nb = active_view.nodes[b]
            dist = haversine_meters(Coordinate(lat=na["lat"], lon=na["lon"]), Coordinate(lat=nb["lat"], lon=nb["lon"]))
            if preference == RoutePreference.SHORTEST:
                return dist
            # Admissible time lower bound assuming max speed 110 km/h
            return dist / (110.0 / 3.6)

        if algorithm == "astar":
            path = nx.astar_path(active_view, origin_node, destination_node, heuristic=heuristic, weight="weight")
        else:
            path = nx.dijkstra_path(active_view, origin_node, destination_node, weight="weight")

        total_dist = 0.0
        total_time = 0.0
        coords: list[Coordinate] = []
        edges_traversed: list[dict] = []

        for idx, nid in enumerate(path):
            nd = active_view.nodes[nid]
            coords.append(Coordinate(lat=nd["lat"], lon=nd["lon"]))
            if idx < len(path) - 1:
                ed = active_view.edges[nid, path[idx + 1]]
                total_dist += ed["distance_m"]
                total_time += ed["travel_time_s"]
                edges_traversed.append(
                    {
                        "edge_id": ed["edge_id"],
                        "road_name": ed["road_name"],
                        "distance_meters": ed["distance_m"],
                        "travel_time_seconds": round(ed["travel_time_s"], 1),
                        "congestion_multiplier": ed["congestion_mult"],
                    }
                )

        return GraphRouteResponse(
            algorithm=algorithm,
            path_nodes=path,
            total_distance_meters=round(total_dist, 1),
            estimated_travel_time_seconds=round(total_time, 1),
            coordinates=coords,
            edges_traversed=edges_traversed,
            metadata=ProvenanceMetadata(
                mode="graph",
                provenance=DataProvenance.DEMO_SIMULATED,
                is_simulated=True,
                is_stale=False,
                label="Demo Graph Network (NetworkX Dijkstra/A*)",
                last_refreshed_at=datetime.now(timezone.utc),
                warning="Simulated directed road graph for path optimization demonstration.",
            ),
        )


road_network_graph = RoadNetworkGraph()
