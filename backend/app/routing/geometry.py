"""Geospatial geometry utilities for bounding boxes, distances, and corridor intersection."""

import math
from typing import Iterable

from app.schemas.common import BoundingBox, Coordinate

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_meters(a: Coordinate, b: Coordinate) -> float:
    """Great-circle distance between two WGS84 coordinates in meters."""
    lat1 = math.radians(a.lat)
    lat2 = math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    sin_dlat = math.sin(dlat / 2.0)
    sin_dlon = math.sin(dlon / 2.0)
    h = sin_dlat * sin_dlat + math.cos(lat1) * math.cos(lat2) * sin_dlon * sin_dlon
    return 2.0 * EARTH_RADIUS_METERS * math.asin(min(1.0, math.sqrt(h)))


def point_to_segment_distance_meters(p: Coordinate, a: Coordinate, b: Coordinate) -> float:
    """Approximate planar-projected distance from point p to segment a-b in meters."""
    lat_scale = math.cos(math.radians((a.lat + b.lat + p.lat) / 3.0))
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * max(0.1, lat_scale)

    ax, ay = a.lon * meters_per_deg_lon, a.lat * meters_per_deg_lat
    bx, by = b.lon * meters_per_deg_lon, b.lat * meters_per_deg_lat
    px, py = p.lon * meters_per_deg_lon, p.lat * meters_per_deg_lat

    dx, dy = bx - ax, by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq <= 1e-6:
        return math.hypot(px - ax, py - ay)

    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len_sq))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def min_distance_to_polyline_meters(point: Coordinate, polyline: list[Coordinate]) -> float:
    """Minimum distance from a point to a route polyline in meters."""
    if not polyline:
        return float("inf")
    if len(polyline) == 1:
        return haversine_meters(point, polyline[0])
    min_dist = float("inf")
    for idx in range(len(polyline) - 1):
        dist = point_to_segment_distance_meters(point, polyline[idx], polyline[idx + 1])
        if dist < min_dist:
            min_dist = dist
    return min_dist


def route_corridor_bbox(points: Iterable[Coordinate], padding_deg: float = 0.03) -> BoundingBox:
    """Compute a padded bounding box covering all supplied coordinates."""
    pts = list(points)
    if not pts:
        return BoundingBox(min_lon=-122.52, min_lat=37.60, max_lon=-122.35, max_lat=37.82)
    lats = [p.lat for p in pts]
    lons = [p.lon for p in pts]
    return BoundingBox(
        min_lon=max(-180.0, min(lons) - padding_deg),
        min_lat=max(-90.0, min(lats) - padding_deg),
        max_lon=min(180.0, max(lons) + padding_deg),
        max_lat=min(90.0, max(lats) + padding_deg),
    )


def sample_polyline_points(polyline: list[Coordinate], max_samples: int = 5) -> list[Coordinate]:
    """Select evenly spaced interior points along a polyline for traffic flow sampling."""
    if len(polyline) <= max_samples:
        return list(polyline)
    step = (len(polyline) - 1) / float(max_samples - 1)
    return [polyline[round(i * step)] for i in range(max_samples)]
