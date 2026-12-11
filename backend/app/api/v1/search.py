"""Location search, autocomplete, forward geocoding, and reverse geocoding endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_provider_registry
from app.providers.base import ProviderError
from app.providers.factory import ProviderRegistry
from app.schemas.common import Coordinate
from app.schemas.search import GeocodeResponse, SearchResponse

router = APIRouter(tags=["Search & Geocoding"])


@router.get("/search", response_model=SearchResponse)
async def search_locations(
    q: str = Query(..., min_length=1, max_length=160, description="Address or place query"),
    limit: int = Query(default=7, ge=1, le=15),
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> SearchResponse:
    provider = registry.get_provider()
    bias = Coordinate(lat=lat, lon=lon) if lat is not None and lon is not None else None
    try:
        results, meta = await provider.search_locations(q, limit=limit, bias=bias)
        return SearchResponse(query=q, results=results, metadata=meta)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/geocode", response_model=GeocodeResponse)
async def forward_geocode(
    q: str = Query(..., min_length=1, max_length=160),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> GeocodeResponse:
    provider = registry.get_provider()
    try:
        results, meta = await provider.search_locations(q, limit=5)
        return GeocodeResponse(
            query=q,
            result=results[0] if results else None,
            alternatives=results[1:] if len(results) > 1 else [],
            metadata=meta,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/reverse-geocode", response_model=GeocodeResponse)
async def reverse_geocode(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> GeocodeResponse:
    provider = registry.get_provider()
    try:
        result, meta = await provider.reverse_geocode(Coordinate(lat=lat, lon=lon))
        return GeocodeResponse(query=f"{lat},{lon}", result=result, metadata=meta)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
