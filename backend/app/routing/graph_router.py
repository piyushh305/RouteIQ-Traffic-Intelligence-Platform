"""Custom NetworkX directed road graph router (Indian urban corridor) using Dijkstra & A*."""

from datetime import datetime, timezone
from typing import Optional

import networkx as nx

from app.routing.geometry import haversine_meters
from app.schemas.common import Coordinate, DataProvenance, ProvenanceMetadata
from app.schemas.routing import GraphRouteResponse, RoutePreference


class RoadNetworkGraph:
    """Directed Indian urban corridor graph respecting one-way streets, access flags, and turn restrictions."""

    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        self.turn_restrictions: set[tuple[str, str, str]] = set()
        self._build_indian_corridor_graph()

    def _build_indian_corridor_graph(self) -> None:
        nodes = {
            "mg_road": Coordinate(lat=12.9756, lon=77.6066),
            "indiranagar": Coordinate(lat=12.9784, lon=77.6408),
            "domlur": Coordinate(lat=12.9610, lon=77.6387),
            "silk_board": Coordinate(lat=12.9177, lon=77.6238),
            "bellandur_orr": Coordinate(lat=12.9279, lon=77.6762),
            "marathahalli": Coordinate(lat=12.9592, lon=77.6974),
            "kr_puram": Coordinate(lat=13.0012, lon=77.6960),
            "hebbal": Coordinate(lat=13.0354, lon=77.5971),
            "whitefield": Coordinate(lat=12.9850, lon=77.7366),
            "kempegowda_airport": Coordinate(lat=13.1986, lon=77.7066),
        }
        for nid, coord in nodes.items():
            self.graph.add_node(nid, lat=coord.lat, lon=coord.lon)

        # (u, v, name, speed_kmh, congestion_mult, one_way, restricted, closed)
        edges = [
            ("mg_road", "indiranagar", "100 Feet / CMH Road", 36.0, 1.30, False, False, False),
            ("mg_road", "domlur", "Inner Ring Road Connector", 42.0, 1.25, False, False, False),
            ("mg_road", "hebbal", "Ballari Road (NH-44)", 62.0, 1.15, False, False, False),
            ("domlur", "silk_board", "Koramangala Inner Ring Rd", 38.0, 1.35, False, False, False),
            ("domlur", "marathahalli", "HAL Old Airport Road", 40.0, 1.28, False, False, False),
            ("silk_board", "bellandur_orr", "ORR Eastbound (Closed Flyover)", 65.0, 4.0, True, False, True),
            ("bellandur_orr", "silk_board", "ORR Westbound", 58.0, 1.40, True, False, False),
            ("silk_board", "marathahalli", "HSR-Sarjapur Bypass", 48.0, 1.25, False, False, False),
            ("bellandur_orr", "marathahalli", "Outer Ring Road", 52.0, 1.30, False, False, False),
            ("indiranagar", "kr_puram", "Old Madras Road (NH-75)", 54.0, 1.18, False, False, False),
            ("marathahalli", "whitefield", "ITPL Main Road", 44.0, 1.22, False, False, False),
            ("kr_puram", "whitefield", "Whitefield Hoodi Corridor", 50.0, 1.15, False, False, False),
            ("hebbal", "kr_puram", "ORR North Segment", 60.0, 1.15, False, False, False),
            ("hebbal", "kempegowda_airport", "NH-44 Airport Expressway", 82.0, 1.06, False, False, False),
        ]

        for u, v, name, speed_kmh, mult, one_way, restricted, closed in edges:
            dist_m = haversine_meters(nodes[u], nodes[v])
            self._add_road_edge(u, v, name, dist_m, speed_kmh, mult, restricted, closed)
            if not one_way:
                self._add_road_edge(v, u, name, dist_m, speed_kmh, mult, restricted, closed)

        self.turn_restrictions.add(("domlur", "silk_board", "bellandur_orr"))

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
            return dist / (100.0 / 3.6)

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
                label="Demo Indian Road Graph (NetworkX Dijkstra/A*)",
                last_refreshed_at=datetime.now(timezone.utc),
                warning="Simulated directed Indian urban road graph for path optimization.",
            ),
        )


road_network_graph = RoadNetworkGraph()
