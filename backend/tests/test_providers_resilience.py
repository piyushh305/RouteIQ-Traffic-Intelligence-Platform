"""Tests for TomTom provider parsing, stale-cache fallback, rate limiting, and Demo provenance."""

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.core.cache import HybridTTLCache
from app.core.config import Settings
from app.core.rate_limit import RateLimitExceededError, SlidingWindowRateLimiter
from app.providers.base import ProviderError
from app.providers.demo import DemoTrafficProvider
from app.providers.factory import ProviderRegistry
from app.providers.tomtom import TomTomProvider
from app.routing.geometry import approx_bbox_area_km2, clamp_bbox_to_max_area, corridor_incident_bboxes
from app.schemas.common import BoundingBox, Coordinate, DataProvenance
from app.schemas.routing import RoutePreference
from app.traffic.analyzer import classify_congestion
from app.schemas.traffic import CongestionLevel


@pytest.mark.asyncio
async def test_demo_provider_provenance_and_search():
    demo = DemoTrafficProvider()
    results, meta = await demo.search_locations("Bengaluru")
    assert len(results) >= 1
    assert any(r.country == "India" for r in results)
    assert meta.is_simulated is True
    assert meta.provenance == DataProvenance.DEMO_SIMULATED
    assert "Demo Mode" in meta.label


def test_congestion_classification_edge_cases():
    assert classify_congestion(None, 80.0)[0] == CongestionLevel.UNKNOWN
    assert classify_congestion(50.0, 0.0)[0] == CongestionLevel.UNKNOWN
    assert classify_congestion(0.0, 80.0, road_closure=True) == (CongestionLevel.CLOSED, 0.0)
    assert classify_congestion(75.0, 80.0)[0] == CongestionLevel.CLEAR
    assert classify_congestion(50.0, 80.0)[0] == CongestionLevel.MODERATE
    assert classify_congestion(30.0, 80.0)[0] == CongestionLevel.HEAVY
    assert classify_congestion(10.0, 80.0)[0] == CongestionLevel.SEVERE


@pytest.mark.asyncio
async def test_rate_limiter_enforces_limit():
    limiter = SlidingWindowRateLimiter(max_requests_per_min=2)
    await limiter.acquire()
    await limiter.acquire()
    with pytest.raises(RateLimitExceededError):
        await limiter.acquire()


@pytest.mark.asyncio
async def test_tomtom_stale_cache_fallback_on_upstream_error():
    settings = Settings(tomtom_api_key="fake-test-key", tomtom_max_retries=0, cache_ttl_incidents_seconds=15)
    cache = HybridTTLCache()
    provider = TomTomProvider(settings, cache)

    mock_ok_response = MagicMock()
    mock_ok_response.status_code = 200
    mock_ok_response.raise_for_status = MagicMock()
    mock_ok_response.json.return_value = {
        "incidents": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-122.40, 37.76]},
                "properties": {
                    "id": "inc-1",
                    "iconCategory": 8,
                    "magnitudeOfDelay": 4,
                    "events": [{"description": "Road closed"}],
                    "roadNumbers": ["US-101"],
                    "delay": 900,
                },
            }
        ]
    }

    provider._client.get = AsyncMock(return_value=mock_ok_response)
    bbox = BoundingBox(min_lon=-122.5, min_lat=37.6, max_lon=-122.3, max_lat=37.8)
    incidents, meta = await provider.get_traffic_incidents(bbox)
    assert len(incidents) == 1
    assert incidents[0].is_road_closure is True
    assert meta.provenance == DataProvenance.LIVE_VERIFIED
    assert meta.is_stale is False

    # Force cache expiration while retaining stale window, then fail upstream
    for entry in cache._store.values():
        entry.expires_at = 0.0
    provider._client.get = AsyncMock(side_effect=httpx.ConnectTimeout("timeout"))

    stale_inc, stale_meta = await provider.get_traffic_incidents(bbox)
    assert len(stale_inc) == 1
    assert stale_meta.is_stale is True
    assert stale_meta.provenance == DataProvenance.CACHED_STALE
    await provider.close()


@pytest.mark.asyncio
async def test_tomtom_raises_when_no_cache_and_api_down():
    settings = Settings(tomtom_api_key="fake-test-key", tomtom_max_retries=0)
    cache = HybridTTLCache()
    provider = TomTomProvider(settings, cache)
    provider._client.get = AsyncMock(side_effect=httpx.ConnectError("offline"))
    with pytest.raises(ProviderError):
        await provider.calculate_routes(
            Coordinate(lat=37.79, lon=-122.39),
            Coordinate(lat=37.62, lon=-122.38),
            RoutePreference.FASTEST,
        )
    await provider.close()


def test_oversized_intercity_bbox_clamped_below_tomtom_limit():
    huge = BoundingBox(min_lon=72.5384, min_lat=12.9549, max_lon=79.6368, max_lat=26.3122)
    assert approx_bbox_area_km2(huge) > 100_000.0
    clamped = clamp_bbox_to_max_area(huge, max_area_km2=8000.0)
    assert approx_bbox_area_km2(clamped) <= 8500.0

    corridor_boxes = corridor_incident_bboxes(
        [Coordinate(lat=12.9756, lon=77.6066), Coordinate(lat=26.3122, lon=72.5384)]
    )
    assert len(corridor_boxes) >= 2
    assert all(approx_bbox_area_km2(b) <= 10_000.0 for b in corridor_boxes)
