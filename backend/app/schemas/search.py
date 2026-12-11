"""Schemas for location search, autocomplete, and geocoding."""

from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import Coordinate, ProvenanceMetadata


class LocationSuggestion(BaseModel):
    id: str
    name: str
    freeform_address: str
    category: str = "Address"
    municipality: Optional[str] = None
    country: Optional[str] = None
    position: Optional[Coordinate] = None
    score: float = Field(default=1.0, ge=0.0)


class SearchResponse(BaseModel):
    query: str
    results: list[LocationSuggestion]
    metadata: ProvenanceMetadata


class GeocodeResponse(BaseModel):
    query: str
    result: Optional[LocationSuggestion] = None
    alternatives: list[LocationSuggestion] = Field(default_factory=list)
    metadata: ProvenanceMetadata
