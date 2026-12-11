"""Abstract provider interface and provider error types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.schemas.common import BoundingBox, Coordinate, ProvenanceMetadata
from app.schemas.routing import RouteOption, RoutePreference
from app.schemas.search import LocationSuggestion
from app.schemas.traffic import TrafficFlowSegment, TrafficIncidentItem


class ProviderError(Exception):
    """Raised when an external traffic/routing provider fails without fallback."""


@dataclass
class ProviderResult:
    data: object
    metadata: ProvenanceMetadata


class TrafficProvider(ABC):
    """Contract implemented by both live TomTom provider and deterministic Demo provider."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier such as 'tomtom' or 'demo'."""

    @abstractmethod
    async def search_locations(
        self, query: str, limit: int = 7, bias: Coordinate | None = None
    ) -> tuple[list[LocationSuggestion], ProvenanceMetadata]:
        """Search places/addresses with optional geographic bias."""

    @abstractmethod
    async def reverse_geocode(
        self, position: Coordinate
    ) -> tuple[LocationSuggestion | None, ProvenanceMetadata]:
        """Convert coordinates to a human-readable address."""

    @abstractmethod
    async def calculate_routes(
        self,
        origin: Coordinate,
        destination: Coordinate,
        preference: RoutePreference,
        max_alternatives: int = 3,
        avoid_tolls: bool = False,
    ) -> tuple[list[RouteOption], ProvenanceMetadata]:
        """Compute traffic-aware routes and alternatives."""

    @abstractmethod
    async def get_traffic_flow(
        self, points: list[Coordinate]
    ) -> tuple[list[TrafficFlowSegment], ProvenanceMetadata]:
        """Retrieve traffic flow metrics for representative corridor points."""

    @abstractmethod
    async def get_traffic_incidents(
        self, bbox: BoundingBox
    ) -> tuple[list[TrafficIncidentItem], ProvenanceMetadata]:
        """Retrieve active traffic incidents inside a bounding box."""

    async def close(self) -> None:
        """Clean up open HTTP clients or resources."""
        return None
