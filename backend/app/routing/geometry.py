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
    """Minimum distance from a point to a route polyline in meters with fast coarse pruning."""
    n = len(polyline)
    if n == 0:
        return float("inf")
    if n == 1:
        return haversine_meters(point, polyline[0])

    # Fast block-stride pruning (~64 points per chunk) so 20k-point inter-city routes evaluate in <1ms
    if n > 128:
        block = 64
        # Generous 0.05 deg (~5.5 km) margin around coarse block bbox
        pad = 0.05
        min_dist = float("inf")
        for start in range(0, n - 1, block):
            end = min(n, start + block + 1)
            chunk = polyline[start:end]
            lats = [c.lat for c in chunk]
            lons = [c.lon for c in chunk]
            if (
                point.lat < min(lats) - pad
                or point.lat > max(lats) + pad
                or point.lon < min(lons) - pad
                or point.lon > max(lons) + pad
            ):
                continue
            for idx in range(start, end - 1):
                dist = point_to_segment_distance_meters(point, polyline[idx], polyline[idx + 1])
                if dist < min_dist:
                    min_dist = dist
        if min_dist < float("inf"):
            return min_dist
        # Fallback to haversine to endpoints if far from all chunks
        return min(haversine_meters(point, polyline[0]), haversine_meters(point, polyline[-1]))

    min_dist = float("inf")
    for idx in range(n - 1):
        dist = point_to_segment_distance_meters(point, polyline[idx], polyline[idx + 1])
        if dist < min_dist:
            min_dist = dist
    return min_dist


def route_corridor_bbox(points: Iterable[Coordinate], padding_deg: float = 0.03) -> BoundingBox:
    """Compute a padded bounding box covering all supplied coordinates."""
    pts = list(points)
    if not pts:
        return BoundingBox(min_lon=77.52, min_lat=12.88, max_lon=77.78, max_lat=13.06)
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


def approx_bbox_area_km2(bbox: BoundingBox) -> float:
    """Estimate geographic bounding box area in km^2."""
    mid_lat = (bbox.min_lat + bbox.max_lat) / 2.0
    km_per_deg_lat = 111.32
    km_per_deg_lon = 111.32 * max(0.1, math.cos(math.radians(mid_lat)))
    height_km = max(0.0, bbox.max_lat - bbox.min_lat) * km_per_deg_lat
    width_km = max(0.0, bbox.max_lon - bbox.min_lon) * km_per_deg_lon
    return height_km * width_km


def clamp_bbox_to_max_area(bbox: BoundingBox, max_area_km2: float = 8000.0) -> BoundingBox:
    """Shrink an oversized bounding box proportionally around its center to stay under TomTom's 10,000 km^2 limit."""
    area = approx_bbox_area_km2(bbox)
    if area <= max_area_km2 or area <= 0.0:
        return bbox
    scale = math.sqrt(max_area_km2 / area)
    c_lat = (bbox.min_lat + bbox.max_lat) / 2.0
    c_lon = (bbox.min_lon + bbox.max_lon) / 2.0
    half_lat = ((bbox.max_lat - bbox.min_lat) / 2.0) * scale
    half_lon = ((bbox.max_lon - bbox.min_lon) / 2.0) * scale
    return BoundingBox(
        min_lon=max(-180.0, round(c_lon - half_lon, 4)),
        min_lat=max(-90.0, round(c_lat - half_lat, 4)),
        max_lon=min(180.0, round(c_lon + half_lon, 4)),
        max_lat=min(90.0, round(c_lat + half_lat, 4)),
    )


def corridor_incident_bboxes(
    points: list[Coordinate], max_area_km2: float = 8000.0, max_boxes: int = 3
) -> list[BoundingBox]:
    """Return 1 bbox for city routes, or up to max_boxes focused corridor bboxes for long inter-city routes."""
    full_bbox = route_corridor_bbox(points)
    if approx_bbox_area_km2(full_bbox) <= max_area_km2:
        return [full_bbox]
    sampled = sample_polyline_points(points, max_samples=max_boxes)
    pad = 0.20  # ~44 km x 44 km (~1,900 km^2) per checkpoint, safely below 10,000 km^2
    return [
        BoundingBox(
            min_lon=max(-180.0, round(pt.lon - pad, 4)),
            min_lat=max(-90.0, round(pt.lat - pad, 4)),
            max_lon=min(180.0, round(pt.lon + pad, 4)),
            max_lat=min(90.0, round(pt.lat + pad, 4)),
        )
        for pt in sampled
    ]
