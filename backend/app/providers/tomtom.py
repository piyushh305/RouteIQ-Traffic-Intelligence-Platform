"""Official TomTom API integration layer with resilience, caching, rate limiting, and validation."""

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import re
import time
from typing import Any, Optional
from urllib.parse import quote

import httpx

from app.core.cache import HybridTTLCache
from app.core.config import Settings
from app.core.logging import metrics_collector
from app.core.rate_limit import (
    RateLimitExceededError,
    RequestDeduplicator,
    SlidingWindowRateLimiter,
)
from app.providers.base import ProviderError, TrafficProvider
from app.routing.geometry import clamp_bbox_to_max_area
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

logger = logging.getLogger(__name__)

TOMTOM_BASE = "https://api.tomtom.com"

_ICON_TO_CATEGORY: dict[int, IncidentCategory] = {
    1: IncidentCategory.ACCIDENT,
    2: IncidentCategory.WEATHER,
    3: IncidentCategory.HAZARD,
    4: IncidentCategory.WEATHER,
    5: IncidentCategory.WEATHER,
    6: IncidentCategory.TRAFFIC_JAM,
    7: IncidentCategory.LANE_RESTRICTION,
    8: IncidentCategory.ROAD_CLOSURE,
    9: IncidentCategory.CONSTRUCTION,
    10: IncidentCategory.WEATHER,
    11: IncidentCategory.WEATHER,
    14: IncidentCategory.HAZARD,
}

_MAGNITUDE_TO_SEVERITY: dict[int, IncidentSeverity] = {
    0: IncidentSeverity.LOW,
    1: IncidentSeverity.LOW,
    2: IncidentSeverity.MODERATE,
    3: IncidentSeverity.HIGH,
    4: IncidentSeverity.CRITICAL,
}


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _hash_key(prefix: str, payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return f"{prefix}:{hashlib.sha256(encoded).hexdigest()[:20]}"


class TomTomProvider(TrafficProvider):
    """Production TomTom REST API v1/v2/v4/v5 provider."""

    def __init__(self, settings: Settings, cache: HybridTTLCache) -> None:
        self._settings = settings
        self._cache = cache
        self._rate_limiter = SlidingWindowRateLimiter(settings.tomtom_rate_limit_per_min)
        self._dedup = RequestDeduplicator()
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.tomtom_request_timeout_seconds),
            headers={"Accept": "application/json"},
        )

    @property
    def provider_name(self) -> str:
        return "tomtom"

    async def close(self) -> None:
        await self._client.aclose()

    def _live_meta(self, is_stale: bool = False, refreshed_at: Optional[str] = None, warning: Optional[str] = None) -> ProvenanceMetadata:
        dt = _parse_iso(refreshed_at) or datetime.now(timezone.utc)
        return ProvenanceMetadata(
            mode="live",
            provenance=DataProvenance.CACHED_STALE if is_stale else DataProvenance.LIVE_VERIFIED,
            is_simulated=False,
            is_stale=is_stale,
            label="Cached TomTom Data (Stale)" if is_stale else "Live Verified — TomTom Traffic",
            last_refreshed_at=dt,
            warning=warning,
        )

    async def _request_with_resilience(
        self,
        endpoint_name: str,
        url: str,
        params: dict[str, Any],
        cache_key: str,
        ttl_seconds: int,
        timeout_seconds: Optional[float] = None,
    ) -> tuple[dict[str, Any], bool, Optional[str]]:
        """Execute cached, deduplicated, rate-limited, retried HTTP GET with stale fallback."""
        cached, is_stale, fetched_iso = await self._cache.get(cache_key, allow_stale=False)
        if cached is not None and not is_stale:
            metrics_collector.record_provider_call("tomtom", endpoint_name, 0.0, cache_status="hit")
            return cached, False, fetched_iso

        async def _perform() -> tuple[dict[str, Any], bool, Optional[str]]:
            query_params = {**params, "key": self._settings.tomtom_api_key}
            last_exc: Optional[Exception] = None
            max_attempts = self._settings.tomtom_max_retries + 1

            for attempt in range(max_attempts):
                start = time.perf_counter()
                try:
                    await self._rate_limiter.acquire()
                    req_kwargs: dict[str, Any] = {"params": query_params}
                    if timeout_seconds is not None:
                        req_kwargs["timeout"] = timeout_seconds
                    resp = await self._client.get(url, **req_kwargs)
                    latency_ms = (time.perf_counter() - start) * 1000.0

                    if resp.status_code == 429:
                        metrics_collector.record_provider_call(
                            "tomtom", endpoint_name, latency_ms, error=True, rate_limited=True
                        )
                        raise RateLimitExceededError("TomTom upstream rate limit (HTTP 429)")

                    resp.raise_for_status()
                    data = resp.json()
                    if not isinstance(data, dict):
                        raise ProviderError("Invalid JSON payload from TomTom")

                    iso = await self._cache.set(cache_key, data, ttl_seconds=ttl_seconds)
                    metrics_collector.record_provider_call("tomtom", endpoint_name, latency_ms, cache_status="miss")
                    return data, False, iso

                except RateLimitExceededError as exc:
                    last_exc = exc
                    break
                except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError, ValueError) as exc:
                    latency_ms = (time.perf_counter() - start) * 1000.0
                    metrics_collector.record_provider_call("tomtom", endpoint_name, latency_ms, error=True)
                    last_exc = exc
                    if isinstance(exc, httpx.HTTPStatusError) and 400 <= exc.response.status_code < 500:
                        break
                    if attempt < max_attempts - 1:
                        await asyncio.sleep(0.4 * (2**attempt))

            # Fallback to stale permitted cache if available
            stale_val, _, stale_iso = await self._cache.get(cache_key, allow_stale=True)
            safe_err = re.sub(r"key=[^&\s'\"]+", "key=***", str(last_exc))
            if stale_val is not None:
                metrics_collector.record_provider_call("tomtom", endpoint_name, 0.0, cache_status="stale")
                logger.warning("Serving stale TomTom cache for %s due to error: %s", endpoint_name, safe_err)
                return stale_val, True, stale_iso

            raise ProviderError(f"TomTom {endpoint_name} failed: {safe_err}") from last_exc

        return await self._dedup.run(cache_key, _perform)

    async def search_locations(
        self, query: str, limit: int = 7, bias: Coordinate | None = None
    ) -> tuple[list[LocationSuggestion], ProvenanceMetadata]:
        clean = query.strip()
        if not clean:
            return [], self._live_meta()

        encoded = quote(clean, safe="")
        url = f"{TOMTOM_BASE}/search/2/search/{encoded}.json"
        params: dict[str, Any] = {
            "typeahead": "true",
            "limit": min(max(limit, 1), 15),
            "language": self._settings.default_language,
        }
        if self._settings.default_country_set.strip():
            params["countrySet"] = self._settings.default_country_set.strip()
        if bias is not None:
            params["lat"] = round(bias.lat, 5)
            params["lon"] = round(bias.lon, 5)

        cache_key = _hash_key(
            "tt_search",
            {
                "q": clean.lower(),
                "limit": limit,
                "country": self._settings.default_country_set,
                "bias": bias.model_dump() if bias else None,
            },
        )
        data, is_stale, iso = await self._request_with_resilience(
            "search", url, params, cache_key, self._settings.cache_ttl_search_seconds
        )

        suggestions: list[LocationSuggestion] = []
        for idx, item in enumerate(data.get("results", [])):
            pos = item.get("position") or {}
            if "lat" not in pos or "lon" not in pos:
                continue
            addr = item.get("address") or {}
            poi = item.get("poi") or {}
            name = poi.get("name") or addr.get("freeformAddress") or clean
            suggestions.append(
                LocationSuggestion(
                    id=str(item.get("id") or f"tt-{idx}"),
                    name=str(name),
                    freeform_address=str(addr.get("freeformAddress") or name),
                    category=str(item.get("type") or "Place"),
                    municipality=addr.get("municipality"),
                    country=addr.get("country"),
                    position=Coordinate(lat=float(pos["lat"]), lon=float(pos["lon"])),
                    score=float(item.get("score") or 1.0),
                )
            )
        warning = "Live search unavailable; showing cached results." if is_stale else None
        return suggestions, self._live_meta(is_stale=is_stale, refreshed_at=iso, warning=warning)

    async def reverse_geocode(
        self, position: Coordinate
    ) -> tuple[LocationSuggestion | None, ProvenanceMetadata]:
        pos_str = f"{position.lat:.6f},{position.lon:.6f}"
        url = f"{TOMTOM_BASE}/search/2/reverseGeocode/{pos_str}.json"
        cache_key = _hash_key("tt_rgeo", pos_str)
        data, is_stale, iso = await self._request_with_resilience(
            "reverseGeocode", url, {"language": "en-US"}, cache_key, self._settings.cache_ttl_search_seconds
        )
        addresses = data.get("addresses") or []
        if not addresses:
            return None, self._live_meta(is_stale=is_stale, refreshed_at=iso)

        first = addresses[0]
        addr = first.get("address") or {}
        freeform = str(addr.get("freeformAddress") or f"{position.lat:.4f}, {position.lon:.4f}")
        suggestion = LocationSuggestion(
            id=f"rgeo-{pos_str}",
            name=freeform.split(",")[0].strip(),
            freeform_address=freeform,
            category="Reverse Geocode",
            municipality=addr.get("municipality"),
            country=addr.get("country"),
            position=position,
            score=1.0,
        )
        return suggestion, self._live_meta(is_stale=is_stale, refreshed_at=iso)

    async def calculate_routes(
        self,
        origin: Coordinate,
        destination: Coordinate,
        preference: RoutePreference,
        max_alternatives: int = 3,
        avoid_tolls: bool = False,
    ) -> tuple[list[RouteOption], ProvenanceMetadata]:
        route_type = "shortest" if preference == RoutePreference.SHORTEST else "fastest"
        locations = f"{origin.lat:.6f},{origin.lon:.6f}:{destination.lat:.6f},{destination.lon:.6f}"
        url = f"{TOMTOM_BASE}/routing/1/calculateRoute/{locations}/json"
        params: dict[str, Any] = {
            "traffic": "true",
            "routeType": route_type,
            "maxAlternatives": min(max(max_alternatives, 0), 5),
            "sectionType": ["traffic", "motorway", "toll"],
            "computeTravelTimeFor": "all",
            "instructionsType": "text",
            "language": self._settings.default_language,
        }
        if avoid_tolls:
            params["avoid"] = "tollRoads"

        cache_key = _hash_key("tt_route", {"loc": locations, "type": route_type, "alt": max_alternatives, "tolls": avoid_tolls, "instr": True})
        data, is_stale, iso = await self._request_with_resilience(
            "calculateRoute",
            url,
            params,
            cache_key,
            self._settings.cache_ttl_route_seconds,
            timeout_seconds=max(20.0, self._settings.tomtom_request_timeout_seconds),
        )

        routes_out: list[RouteOption] = []
        now = datetime.now(timezone.utc)
        for idx, route in enumerate(data.get("routes", [])):
            summary = route.get("summary") or {}
            legs = route.get("legs") or []
            raw_points = legs[0].get("points", []) if legs else []
            full_coords = [
                Coordinate(lat=float(pt["latitude"]), lon=float(pt["longitude"]))
                for pt in raw_points
                if "latitude" in pt and "longitude" in pt
            ]
            if len(full_coords) < 2:
                continue

            raw_count = len(full_coords)
            if raw_count > 1000:
                step = max(1, raw_count // 800)
                coords = full_coords[::step]
                if coords[-1] != full_coords[-1]:
                    coords.append(full_coords[-1])
            else:
                coords = full_coords
            idx_scale = (len(coords) - 1) / float(max(1, raw_count - 1))

            travel_sec = max(1, int(summary.get("travelTimeInSeconds") or 60))
            delay_sec = max(0, int(summary.get("trafficDelayInSeconds") or 0))
            dist_m = max(1, int(summary.get("lengthInMeters") or 100))
            dep_dt = _parse_iso(summary.get("departureTime")) or now
            arr_dt = _parse_iso(summary.get("arrivalTime")) or (dep_dt + timedelta(seconds=travel_sec))

            sections: list[RouteSectionTraffic] = []
            for sec in route.get("sections", []):
                if sec.get("sectionType") != "TRAFFIC":
                    continue
                sec_delay = max(0, int(sec.get("delayInSeconds") or 0))
                cat = str(sec.get("simpleCategory") or "").upper()
                is_closed = "CLOSED" in cat
                if is_closed:
                    cong = CongestionLevel.CLOSED
                elif "JAM" in cat or sec_delay >= 180:
                    cong = CongestionLevel.SEVERE
                elif "SLOW" in cat or sec_delay >= 60:
                    cong = CongestionLevel.HEAVY
                elif sec_delay > 0:
                    cong = CongestionLevel.MODERATE
                else:
                    cong = CongestionLevel.CLEAR
                sections.append(
                    RouteSectionTraffic(
                        start_point_index=round(int(sec.get("startPointIndex") or 0) * idx_scale),
                        end_point_index=round(int(sec.get("endPointIndex") or max(0, raw_count - 1)) * idx_scale),
                        congestion_level=cong,
                        delay_seconds=sec_delay,
                        speed_kmh=sec.get("effectiveSpeedInKmh"),
                        is_closure=is_closed,
                    )
                )

            free_time = max(1, travel_sec - delay_sec)
            delay_ratio = delay_sec / free_time
            if any(s.is_closure for s in sections):
                overall_cong = CongestionLevel.CLOSED
            elif delay_ratio >= 0.45:
                overall_cong = CongestionLevel.SEVERE
            elif delay_ratio >= 0.25:
                overall_cong = CongestionLevel.HEAVY
            elif delay_ratio >= 0.08:
                overall_cong = CongestionLevel.MODERATE
            else:
                overall_cong = CongestionLevel.CLEAR

            raw_instructions = ((route.get("guidance") or {}).get("instructions")) or []
            instructions: list[RouteInstruction] = []
            for inst_idx, inst in enumerate(raw_instructions):
                pt = inst.get("point") or {}
                if "latitude" not in pt or "longitude" not in pt:
                    continue
                msg = str(inst.get("message") or inst.get("street") or "Continue straight")
                instructions.append(
                    RouteInstruction(
                        index=inst_idx,
                        maneuver=str(inst.get("maneuver") or "STRAIGHT"),
                        message=msg,
                        street=inst.get("street"),
                        route_offset_meters=max(0, int(inst.get("routeOffsetInMeters") or 0)),
                        travel_time_seconds=max(0, int(inst.get("travelTimeInSeconds") or 0)),
                        point=Coordinate(lat=float(pt["latitude"]), lon=float(pt["longitude"])),
                    )
                )

            routes_out.append(
                RouteOption(
                    route_id=f"tt-route-{idx + 1}",
                    name="Fastest Route" if idx == 0 else f"Alternative {idx}",
                    distance_meters=dist_m,
                    travel_time_seconds=travel_sec,
                    traffic_delay_seconds=delay_sec,
                    departure_time=dep_dt,
                    arrival_time=arr_dt,
                    congestion_level=overall_cong,
                    data_confidence=0.92 if not is_stale else 0.72,
                    recommendation_reason="TomTom traffic-aware route",
                    coordinates=coords,
                    traffic_sections=sections,
                    instructions=instructions,
                    has_confirmed_closure=any(s.is_closure for s in sections),
                )
            )

        warning = "TomTom Routing API unavailable; serving cached routes." if is_stale else None
        return routes_out, self._live_meta(is_stale=is_stale, refreshed_at=iso, warning=warning)

    async def get_traffic_flow(
        self, points: list[Coordinate]
    ) -> tuple[list[TrafficFlowSegment], ProvenanceMetadata]:
        if not points:
            return [], self._live_meta()

        # Limit points per call batch to protect API quota
        sampled = points[:6]
        segments: list[TrafficFlowSegment] = []
        any_stale = False
        latest_iso: Optional[str] = None

        async def _fetch_one(idx: int, pt: Coordinate) -> Optional[TrafficFlowSegment]:
            nonlocal any_stale, latest_iso
            point_str = f"{pt.lat:.5f},{pt.lon:.5f}"
            url = f"{TOMTOM_BASE}/traffic/services/4/flowSegmentData/absolute/10/json"
            cache_key = _hash_key("tt_flow", point_str)
            data, is_stale, iso = await self._request_with_resilience(
                "flowSegmentData",
                url,
                {"point": point_str, "unit": "KMPH"},
                cache_key,
                self._settings.cache_ttl_flow_seconds,
            )
            if is_stale:
                any_stale = True
            latest_iso = iso or latest_iso
            flow = data.get("flowSegmentData")
            if not isinstance(flow, dict):
                return None

            curr_speed = flow.get("currentSpeed")
            free_speed = flow.get("freeFlowSpeed")
            curr_speed_f = float(curr_speed) if isinstance(curr_speed, (int, float)) and curr_speed >= 0 else None
            free_speed_f = float(free_speed) if isinstance(free_speed, (int, float)) and free_speed > 0 else None
            closure = bool(flow.get("roadClosure", False))
            cong, ratio = classify_congestion(curr_speed_f, free_speed_f, road_closure=closure)

            curr_tt = flow.get("currentTravelTime")
            free_tt = flow.get("freeFlowTravelTime")
            delay = max(0, int(curr_tt - free_tt)) if isinstance(curr_tt, int) and isinstance(free_tt, int) else 0

            raw_coords = (flow.get("coordinates") or {}).get("coordinate") or []
            coords = [
                Coordinate(lat=float(c["latitude"]), lon=float(c["longitude"]))
                for c in raw_coords
                if "latitude" in c and "longitude" in c
            ] or [pt]

            return TrafficFlowSegment(
                segment_id=f"tt-seg-{idx}-{point_str}",
                road_name=f"Corridor Segment ({flow.get('frc') or 'Road'})",
                frc=flow.get("frc"),
                current_speed_kmh=curr_speed_f,
                free_flow_speed_kmh=free_speed_f,
                speed_ratio=ratio,
                current_travel_time_sec=curr_tt if isinstance(curr_tt, int) and curr_tt >= 0 else None,
                free_flow_travel_time_sec=free_tt if isinstance(free_tt, int) and free_tt >= 0 else None,
                delay_seconds=delay,
                confidence=float(flow.get("confidence") or 0.0),
                road_closure=closure,
                congestion_level=cong,
                coordinates=coords,
                provenance=DataProvenance.CACHED_STALE if is_stale else DataProvenance.LIVE_VERIFIED,
                observed_at=_parse_iso(iso) or datetime.now(timezone.utc),
            )

        results = await asyncio.gather(*(_fetch_one(i, p) for i, p in enumerate(sampled)), return_exceptions=True)
        for item in results:
            if isinstance(item, TrafficFlowSegment):
                segments.append(item)

        warning = "Traffic flow partly served from stale cache." if any_stale else None
        return segments, self._live_meta(is_stale=any_stale, refreshed_at=latest_iso, warning=warning)

    async def get_traffic_incidents(
        self, bbox: BoundingBox
    ) -> tuple[list[TrafficIncidentItem], ProvenanceMetadata]:
        safe_bbox = clamp_bbox_to_max_area(bbox, max_area_km2=8000.0)
        bbox_str = f"{safe_bbox.min_lon:.4f},{safe_bbox.min_lat:.4f},{safe_bbox.max_lon:.4f},{safe_bbox.max_lat:.4f}"
        url = f"{TOMTOM_BASE}/traffic/services/5/incidentDetails"
        fields = "{incidents{type,geometry{type,coordinates},properties{id,iconCategory,magnitudeOfDelay,events{description,code,iconCategory},startTime,endTime,from,to,length,delay,roadNumbers}}}"
        params = {
            "bbox": bbox_str,
            "fields": fields,
            "language": "en-US",
            "timeValidityFilter": "present",
        }
        cache_key = _hash_key("tt_inc", bbox_str)
        data, is_stale, iso = await self._request_with_resilience(
            "incidentDetails", url, params, cache_key, self._settings.cache_ttl_incidents_seconds
        )

        incidents_out: list[TrafficIncidentItem] = []
        for idx, inc in enumerate(data.get("incidents", [])):
            props = inc.get("properties") or {}
            geom = inc.get("geometry") or {}
            raw_coords = geom.get("coordinates") or []
            geom_type = geom.get("type")

            points: list[Coordinate] = []
            if geom_type == "Point" and len(raw_coords) >= 2:
                points = [Coordinate(lat=float(raw_coords[1]), lon=float(raw_coords[0]))]
            elif geom_type in ("LineString", "MultiPoint"):
                points = [
                    Coordinate(lat=float(c[1]), lon=float(c[0]))
                    for c in raw_coords
                    if isinstance(c, list) and len(c) >= 2
                ]
            if not points:
                continue

            icon_cat = int(props.get("iconCategory") or 0)
            mag = int(props.get("magnitudeOfDelay") or 0)
            category = _ICON_TO_CATEGORY.get(icon_cat, IncidentCategory.OTHER)
            severity = _MAGNITUDE_TO_SEVERITY.get(mag, IncidentSeverity.MODERATE)
            events = props.get("events") or []
            desc = "; ".join(str(e.get("description")) for e in events if e.get("description")) or category.value.replace("_", " ").title()
            road_nums = props.get("roadNumbers") or []
            road_name = ", ".join(str(r) for r in road_nums) if road_nums else props.get("from")
            is_closure = category == IncidentCategory.ROAD_CLOSURE or icon_cat == 8

            incidents_out.append(
                TrafficIncidentItem(
                    id=str(props.get("id") or f"tt-inc-{idx}"),
                    category=category,
                    severity=IncidentSeverity.CRITICAL if is_closure else severity,
                    title=f"{category.value.replace('_', ' ').title()}{' — ' + road_name if road_name else ''}",
                    description=desc,
                    road_name=road_name,
                    from_location=props.get("from"),
                    to_location=props.get("to"),
                    delay_seconds=max(0, int(props.get("delay") or 0)),
                    is_road_closure=is_closure,
                    position=points[0],
                    geometry_points=points,
                    start_time=_parse_iso(props.get("startTime")),
                    end_time=_parse_iso(props.get("endTime")),
                    provenance=DataProvenance.CACHED_STALE if is_stale else DataProvenance.LIVE_VERIFIED,
                    confidence=0.75 if is_stale else 0.95,
                    verified=True,
                    source_name="TomTom Traffic Incidents v5",
                )
            )

        warning = "Incident feed unavailable; showing cached incidents." if is_stale else None
        return incidents_out, self._live_meta(is_stale=is_stale, refreshed_at=iso, warning=warning)
