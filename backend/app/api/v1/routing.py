"""Traffic-aware routing, independent ranking, graph routing, and dynamic rerouting endpoints."""

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_anomaly_service,
    get_app_settings,
    get_forecast_service,
    get_provider_registry,
)
from app.core.config import Settings
from app.database.models import RouteCalculationLog
from app.database.session import get_db_session
from app.ml.anomaly import AnomalyDetectorService
from app.ml.forecasting import CongestionForecastService
from app.providers.base import ProviderError
from app.providers.factory import ProviderRegistry
from app.routing.geometry import corridor_incident_bboxes, sample_polyline_points
from app.routing.graph_router import road_network_graph
from app.routing.ranker import evaluate_reroute, rank_routes
from app.schemas.routing import (
    GraphRouteRequest,
    GraphRouteResponse,
    RerouteCheckRequest,
    RerouteDecision,
    RouteRequest,
    RouteResponse,
)

router = APIRouter(tags=["Routing"])


@router.post("/routes", response_model=RouteResponse)
async def calculate_ranked_routes(
    req: RouteRequest,
    registry: ProviderRegistry = Depends(get_provider_registry),
    forecast_service: CongestionForecastService = Depends(get_forecast_service),
    anomaly_service: AnomalyDetectorService = Depends(get_anomaly_service),
    db: AsyncSession = Depends(get_db_session),
) -> RouteResponse:
    provider = registry.get_provider()
    try:
        routes, route_meta = await provider.calculate_routes(
            origin=req.origin,
            destination=req.destination,
            preference=req.preference,
            max_alternatives=req.max_alternatives,
            avoid_tolls=req.avoid_tolls,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    primary_pts = routes[0].coordinates if routes else [req.origin, req.destination]
    bboxes = corridor_incident_bboxes(primary_pts)

    incidents = []
    flows = []
    try:
        inc_batches = await asyncio.gather(
            *(provider.get_traffic_incidents(b) for b in bboxes),
            return_exceptions=True,
        )
        seen_ids: set[str] = set()
        for batch in inc_batches:
            if isinstance(batch, tuple):
                for inc in batch[0]:
                    if inc.id not in seen_ids:
                        seen_ids.add(inc.id)
                        incidents.append(inc)
    except Exception:
        incidents = []

    try:
        sample_pts = sample_polyline_points(routes[0].coordinates, max_samples=5) if routes else [req.origin, req.destination]
        flows, _ = await provider.get_traffic_flow(sample_pts)
    except ProviderError:
        flows = []

    anomalies = anomaly_service.detect(flows, incidents)

    # Estimate predicted future congestion extra delay if ML gate is active
    predicted_extra: dict[str, int] = {}
    if forecast_service.is_production_enabled and flows:
        avg_curr = sum(f.current_speed_kmh or 50.0 for f in flows) / len(flows)
        avg_free = sum(f.free_flow_speed_kmh or 65.0 for f in flows) / len(flows)
        fc = forecast_service.predict(
            segment_id="corridor-summary",
            road_name="Active Route Corridor",
            current_speed_kmh=avg_curr,
            free_flow_speed_kmh=avg_free,
            nearby_incidents=len(incidents),
        )
        pred_15 = fc.forecasts[0].predicted_speed_kmh
        if pred_15 < avg_curr * 0.90:
            degradation_ratio = max(0.0, (avg_curr - pred_15) / max(10.0, avg_curr))
            for r in routes:
                if not r.has_confirmed_closure:
                    predicted_extra[r.route_id] = int(round(r.travel_time_seconds * degradation_ratio * 0.25))

    ranked_routes, recommended_id = rank_routes(
        routes=routes,
        preference=req.preference,
        incidents=incidents,
        anomalies=anomalies,
        predicted_delay_by_route=predicted_extra,
    )

    best_route = next((r for r in ranked_routes if r.is_recommended), None)
    log_row = RouteCalculationLog(
        preference=req.preference.value,
        provider_mode=provider.provider_name,
        recommended_route_id=recommended_id,
        alternatives_count=len(ranked_routes),
        best_travel_time_seconds=best_route.travel_time_seconds if best_route else 0,
        best_distance_meters=best_route.distance_meters if best_route else 0,
        closures_avoided=sum(1 for r in ranked_routes if r.has_confirmed_closure),
    )
    db.add(log_row)
    await db.commit()

    return RouteResponse(
        origin=req.origin,
        destination=req.destination,
        origin_label=req.origin_label,
        destination_label=req.destination_label,
        preference=req.preference,
        recommended_route_id=recommended_id,
        routes=ranked_routes,
        incidents_in_corridor=incidents,
        metadata=route_meta,
    )


@router.post("/routes/reroute-check", response_model=RerouteDecision)
async def check_dynamic_reroute(
    req: RerouteCheckRequest,
    registry: ProviderRegistry = Depends(get_provider_registry),
    anomaly_service: AnomalyDetectorService = Depends(get_anomaly_service),
    settings: Settings = Depends(get_app_settings),
) -> RerouteDecision:
    provider = registry.get_provider()
    try:
        routes, route_meta = await provider.calculate_routes(
            origin=req.origin,
            destination=req.destination,
            preference=req.preference,
            max_alternatives=3,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    primary_pts = routes[0].coordinates if routes else [req.origin, req.destination]
    bboxes = corridor_incident_bboxes(primary_pts)
    incidents = []
    try:
        inc_batches = await asyncio.gather(
            *(provider.get_traffic_incidents(b) for b in bboxes),
            return_exceptions=True,
        )
        seen_ids: set[str] = set()
        for batch in inc_batches:
            if isinstance(batch, tuple):
                for inc in batch[0]:
                    if inc.id not in seen_ids:
                        seen_ids.add(inc.id)
                        incidents.append(inc)
    except Exception:
        incidents = []

    ranked, _ = rank_routes(routes, req.preference, incidents, [])
    return evaluate_reroute(req, ranked, route_meta, settings)


@router.post("/routes/graph", response_model=GraphRouteResponse)
async def calculate_graph_route(req: GraphRouteRequest) -> GraphRouteResponse:
    try:
        return road_network_graph.shortest_path(
            origin_node=req.origin_node,
            destination_node=req.destination_node,
            algorithm=req.algorithm,
            preference=req.preference,
            blocked_edges=req.blocked_edges,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=409, detail=f"No navigable path found: {exc}") from exc


@router.get("/routes/graph/nodes")
async def list_graph_nodes() -> dict:
    nodes = [
        {"id": nid, "lat": data["lat"], "lon": data["lon"]}
        for nid, data in road_network_graph.graph.nodes(data=True)
    ]
    return {"nodes": nodes}
