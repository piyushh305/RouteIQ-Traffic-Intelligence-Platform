"""Live traffic flow, incidents, anomalies, and status endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_anomaly_service, get_provider_registry
from app.database.session import get_db_session
from app.ml.anomaly import AnomalyDetectorService
from app.providers.base import ProviderError
from app.providers.factory import ProviderRegistry
from app.schemas.common import BoundingBox, Coordinate
from app.schemas.traffic import (
    TrafficAnomaliesResponse,
    TrafficFlowResponse,
    TrafficIncidentsResponse,
    TrafficStatusSummary,
)
from app.services.crowdsource import list_active_reports
from app.traffic.analyzer import summarize_traffic_status

router = APIRouter(prefix="/traffic", tags=["Traffic Intelligence"])


def _parse_points(points_str: str) -> list[Coordinate]:
    coords: list[Coordinate] = []
    for token in points_str.split(";"):
        token = token.strip()
        if not token:
            continue
        parts = token.split(",")
        if len(parts) != 2:
            raise ValueError(f"Invalid coordinate '{token}'; expected lat,lon")
        coords.append(Coordinate(lat=float(parts[0]), lon=float(parts[1])))
    return coords


@router.get("/flow", response_model=TrafficFlowResponse)
async def get_traffic_flow(
    points: str = Query(
        default="37.768,-122.405;37.721,-122.438;37.685,-122.401;37.648,-122.392",
        description="Semicolon-separated lat,lon corridor sample points",
    ),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> TrafficFlowResponse:
    try:
        parsed = _parse_points(points)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    provider = registry.get_provider()
    try:
        segments, meta = await provider.get_traffic_flow(parsed)
        return TrafficFlowResponse(segments=segments, metadata=meta)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/incidents", response_model=TrafficIncidentsResponse)
async def get_traffic_incidents(
    min_lon: float = Query(default=-122.52, ge=-180.0, le=180.0),
    min_lat: float = Query(default=37.60, ge=-90.0, le=90.0),
    max_lon: float = Query(default=-122.34, ge=-180.0, le=180.0),
    max_lat: float = Query(default=37.82, ge=-90.0, le=90.0),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> TrafficIncidentsResponse:
    if min_lon >= max_lon or min_lat >= max_lat:
        raise HTTPException(status_code=422, detail="Invalid bounding box: min must be < max")
    bbox = BoundingBox(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)
    provider = registry.get_provider()
    try:
        incidents, meta = await provider.get_traffic_incidents(bbox)
        return TrafficIncidentsResponse(incidents=incidents, metadata=meta)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/anomalies", response_model=TrafficAnomaliesResponse)
async def get_traffic_anomalies(
    min_lon: float = Query(default=-122.52, ge=-180.0, le=180.0),
    min_lat: float = Query(default=37.60, ge=-90.0, le=90.0),
    max_lon: float = Query(default=-122.34, ge=-180.0, le=180.0),
    max_lat: float = Query(default=37.82, ge=-90.0, le=90.0),
    registry: ProviderRegistry = Depends(get_provider_registry),
    anomaly_service: AnomalyDetectorService = Depends(get_anomaly_service),
) -> TrafficAnomaliesResponse:
    bbox = BoundingBox(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat)
    provider = registry.get_provider()
    center = Coordinate(lat=(min_lat + max_lat) / 2.0, lon=(min_lon + max_lon) / 2.0)
    pts = [
        Coordinate(lat=min_lat + 0.25 * (max_lat - min_lat), lon=min_lon + 0.3 * (max_lon - min_lon)),
        center,
        Coordinate(lat=min_lat + 0.75 * (max_lat - min_lat), lon=min_lon + 0.7 * (max_lon - min_lon)),
    ]
    try:
        flows, meta = await provider.get_traffic_flow(pts)
        incidents, _ = await provider.get_traffic_incidents(bbox)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    anomalies = anomaly_service.detect(flows, incidents)
    return TrafficAnomaliesResponse(anomalies=anomalies, metadata=meta)


@router.get("/status", response_model=TrafficStatusSummary)
async def get_traffic_status(
    min_lon: float = Query(default=-122.52, ge=-180.0, le=180.0),
    min_lat: float = Query(default=37.60, ge=-90.0, le=90.0),
    max_lon: float = Query(default=-122.34, ge=-180.0, le=180.0),
    max_lat: float = Query(default=37.82, ge=-90.0, le=90.0),
    registry: ProviderRegistry = Depends(get_provider_registry),
    anomaly_service: AnomalyDetectorService = Depends(get_anomaly_service),
    db: AsyncSession = Depends(get_db_session),
) -> TrafficStatusSummary:
    bbox = BoundingBox(min_lon=min_lon, min_lat=min_lat, max_lon=max_lat, max_lat=max_lat)
    provider = registry.get_provider()
    pts = [
        Coordinate(lat=min_lat + 0.25 * (max_lat - min_lat), lon=min_lon + 0.35 * (max_lon - min_lon)),
        Coordinate(lat=(min_lat + max_lat) / 2.0, lon=(min_lon + max_lon) / 2.0),
        Coordinate(lat=min_lat + 0.75 * (max_lat - min_lat), lon=min_lon + 0.65 * (max_lon - min_lon)),
    ]
    try:
        flows, meta = await provider.get_traffic_flow(pts)
        incidents, _ = await provider.get_traffic_incidents(bbox)
    except ProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    anomalies = anomaly_service.detect(flows, incidents)
    reports = await list_active_reports(db)
    return summarize_traffic_status(flows, incidents, anomalies, len(reports), meta)
