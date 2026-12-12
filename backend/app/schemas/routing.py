"""Schemas for traffic-aware routing, ranking, explanations, and dynamic rerouting."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import Coordinate, ProvenanceMetadata
from app.schemas.traffic import CongestionLevel, TrafficIncidentItem


class RoutePreference(str, Enum):
    FASTEST = "fastest"
    SHORTEST = "shortest"
    LEAST_CONGESTED = "least_congested"
    BALANCED = "balanced"


class RouteSectionTraffic(BaseModel):
    start_point_index: int
    end_point_index: int
    congestion_level: CongestionLevel
    delay_seconds: int = 0
    speed_kmh: Optional[float] = None
    is_closure: bool = False


class RouteInstruction(BaseModel):
    index: int
    maneuver: str = "STRAIGHT"
    message: str
    street: Optional[str] = None
    route_offset_meters: int = Field(default=0, ge=0)
    travel_time_seconds: int = Field(default=0, ge=0)
    point: Coordinate


class RouteRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    origin_label: str = "Origin"
    destination_label: str = "Destination"
    preference: RoutePreference = RoutePreference.BALANCED
    max_alternatives: int = Field(default=3, ge=0, le=4)
    avoid_tolls: bool = False


class RouteOption(BaseModel):
    route_id: str
    name: str
    is_recommended: bool = False
    is_available: bool = True
    availability_status: str = "Available"
    rank: int = 1
    score: float = 0.0
    distance_meters: int = Field(..., ge=0)
    travel_time_seconds: int = Field(..., ge=0)
    traffic_delay_seconds: int = Field(default=0, ge=0)
    departure_time: datetime
    arrival_time: datetime
    congestion_level: CongestionLevel
    data_confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    predicted_extra_delay_seconds: int = Field(default=0, ge=0)
    recommendation_reason: str = ""
    exclusion_reason: Optional[str] = None
    coordinates: list[Coordinate]
    traffic_sections: list[RouteSectionTraffic] = Field(default_factory=list)
    instructions: list[RouteInstruction] = Field(default_factory=list)
    relevant_incidents: list[TrafficIncidentItem] = Field(default_factory=list)
    has_confirmed_closure: bool = False
    has_suspected_anomaly: bool = False


class RouteResponse(BaseModel):
    origin: Coordinate
    destination: Coordinate
    origin_label: str
    destination_label: str
    preference: RoutePreference
    recommended_route_id: Optional[str] = None
    routes: list[RouteOption]
    incidents_in_corridor: list[TrafficIncidentItem] = Field(default_factory=list)
    metadata: ProvenanceMetadata


class RerouteCheckRequest(BaseModel):
    current_route_id: str
    current_travel_time_seconds: int = Field(..., ge=1)
    user_position: Optional[Coordinate] = None
    origin: Coordinate
    destination: Coordinate
    preference: RoutePreference = RoutePreference.BALANCED
    last_reroute_at: Optional[datetime] = None


class RerouteDecision(BaseModel):
    should_reroute: bool
    trigger_reason: Optional[str] = None
    cooldown_active: bool = False
    cooldown_remaining_seconds: int = 0
    time_saved_seconds: int = 0
    new_recommended_route: Optional[RouteOption] = None
    metadata: ProvenanceMetadata


class GraphRouteRequest(BaseModel):
    origin_node: str
    destination_node: str
    algorithm: str = Field(default="astar", pattern="^(astar|dijkstra)$")
    preference: RoutePreference = RoutePreference.FASTEST
    blocked_edges: list[str] = Field(default_factory=list)


class GraphRouteResponse(BaseModel):
    algorithm: str
    path_nodes: list[str]
    total_distance_meters: float
    estimated_travel_time_seconds: float
    coordinates: list[Coordinate]
    edges_traversed: list[dict]
    metadata: ProvenanceMetadata
