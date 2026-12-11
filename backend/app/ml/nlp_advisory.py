"""Structured NLP parser for authorized official traffic advisory text."""

import re

from app.schemas.common import DataProvenance
from app.schemas.ml import ParsedAdvisoryIncident
from app.schemas.traffic import IncidentCategory, IncidentSeverity

_ROAD_PATTERN = re.compile(
    r"\b(?:NH-?\d+[A-Z]?|SH-?\d+[A-Z]?|ORR|Outer Ring Road|Inner Ring Road|"
    r"Eastern Express Highway|Western Express Highway|Eastern Freeway|Bandra-Worli Sea Link|"
    r"US-?\d+|I-?\d+|Route\s+\d+|"
    r"(?:[A-Z0-9][a-zA-Z0-9\-\.]*\s+){1,4}(?:Expressway|Freeway|Highway|Ring Road|Main Rd|Main Road|Marg|Flyover|Bridge|Tunnel|Blvd|Avenue|Street|Road|Rd))\b"
)
_LOCATION_PATTERN = re.compile(
    r"\b(?:at|near|between|from|exit|towards)\s+([A-Z0-9][A-Za-z0-9\s,&/\-]{2,55}?)(?=[.,;\n]|\buntil\b|\btill\b|\bfrom\b|\bdue\b|$)",
    re.IGNORECASE,
)
_TIME_START_PATTERN = re.compile(
    r"\b(?:effective|starting|since|from)\s+([0-9]{1,2}:[0-9]{2}(?:\s?[AP]M)?|immediately|[A-Z][a-z]+\s+\d{1,2})",
    re.IGNORECASE,
)
_TIME_END_PATTERN = re.compile(
    r"\b(?:until|expected\s+(?:to\s+)?(?:clear|reopen|end)\s+(?:by|at)?|through)\s+([0-9]{1,2}:[0-9]{2}(?:\s?[AP]M)?|[A-Z][a-z]+\s+\d{1,2})",
    re.IGNORECASE,
)


def parse_traffic_advisory(raw_text: str, source_name: str = "Official Traffic Advisory Feed") -> ParsedAdvisoryIncident:
    """Extract structured incident attributes from official advisory prose."""
    text = " ".join(raw_text.strip().split())
    lower = text.lower()

    road_matches = _ROAD_PATTERN.findall(text)
    road_name = road_matches[0].strip() if road_matches else "Unspecified Corridor"

    loc_match = _LOCATION_PATTERN.search(text)
    location_text = loc_match.group(1).strip() if loc_match else road_name

    start_match = _TIME_START_PATTERN.search(text)
    end_match = _TIME_END_PATTERN.search(text)

    keywords: list[str] = []
    if any(k in lower for k in ("all lanes closed", "road closed", "full closure", "closed in both", "emergency closure")):
        category = IncidentCategory.ROAD_CLOSURE
        is_closure = True
        severity = IncidentSeverity.CRITICAL
        keywords.append("road_closure")
    elif any(k in lower for k in ("collision", "accident", "crash", "overturned", "multi-vehicle")):
        category = IncidentCategory.ACCIDENT
        is_closure = "closed" in lower
        severity = IncidentSeverity.CRITICAL if is_closure else IncidentSeverity.HIGH
        keywords.append("accident")
    elif any(k in lower for k in ("construction", "roadwork", "resurfacing", "maintenance", "utility work")):
        category = IncidentCategory.CONSTRUCTION
        is_closure = False
        severity = IncidentSeverity.MODERATE
        keywords.append("construction")
    elif any(k in lower for k in ("lane closed", "lane blocked", "right lane", "left lane", "shoulder closed")):
        category = IncidentCategory.LANE_RESTRICTION
        is_closure = False
        severity = IncidentSeverity.MODERATE
        keywords.append("lane_restriction")
    elif any(k in lower for k in ("flood", "fog", "ice", "storm", "snow", "high wind")):
        category = IncidentCategory.WEATHER
        is_closure = "closed" in lower
        severity = IncidentSeverity.HIGH if is_closure else IncidentSeverity.MODERATE
        keywords.append("weather")
    elif any(k in lower for k in ("fallen tree", "debris", "hazard", "stalled")):
        category = IncidentCategory.HAZARD
        is_closure = "blocked" in lower
        severity = IncidentSeverity.HIGH if is_closure else IncidentSeverity.MODERATE
        keywords.append("hazard")
    else:
        category = IncidentCategory.OTHER
        is_closure = False
        severity = IncidentSeverity.LOW

    if "major delay" in lower or "severe" in lower or "emergency" in lower:
        if severity in (IncidentSeverity.LOW, IncidentSeverity.MODERATE):
            severity = IncidentSeverity.HIGH
        keywords.append("high_severity")

    confidence = 0.65
    if road_matches:
        confidence += 0.15
    if loc_match:
        confidence += 0.10
    if start_match or end_match:
        confidence += 0.05

    return ParsedAdvisoryIncident(
        road_name=road_name,
        incident_type=category,
        location_text=location_text,
        start_time_text=start_match.group(1).strip() if start_match else None,
        expected_end_time_text=end_match.group(1).strip() if end_match else None,
        severity=severity,
        source=source_name,
        confidence=round(min(0.98, confidence), 2),
        is_road_closure=is_closure,
        extracted_keywords=keywords,
        provenance=DataProvenance.LIVE_VERIFIED,
    )
