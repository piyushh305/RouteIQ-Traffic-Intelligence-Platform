"""Crowdsourced incident reporting service with deduplication, expiry, moderation, and privacy."""

from datetime import datetime, timedelta, timezone
import html
from typing import Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import CrowdsourcedReport
from app.routing.geometry import haversine_meters
from app.schemas.common import Coordinate, DataProvenance
from app.schemas.reports import (
    CrowdsourcedReportCreate,
    CrowdsourcedReportItem,
    ModerationStatus,
)
from app.schemas.traffic import IncidentCategory

DUPLICATE_RADIUS_METERS = 400.0
DEFAULT_REPORT_TTL_HOURS = 2


def _round_privacy_coord(val: float) -> float:
    """Round coordinates to 3 decimals (~110m) to avoid storing exact user GPS locations."""
    return round(val, 3)


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes to UTC-aware datetimes."""
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _to_item(row: CrowdsourcedReport) -> CrowdsourcedReportItem:
    return CrowdsourcedReportItem(
        id=row.id,
        category=IncidentCategory(row.category),
        position=Coordinate(lat=row.lat_rounded, lon=row.lon_rounded),
        road_name=row.road_name,
        description=row.description,
        status=ModerationStatus(row.status),
        provenance=DataProvenance.USER_UNVERIFIED,
        confidence_score=round(row.confidence_score, 2),
        corroboration_count=row.corroboration_count,
        created_at=_ensure_utc(row.created_at),
        expires_at=_ensure_utc(row.expires_at),
    )


async def submit_report(
    session: AsyncSession,
    payload: CrowdsourcedReportCreate,
) -> tuple[CrowdsourcedReportItem, bool, str]:
    """Create or corroborate a crowdsourced report with duplicate detection and text sanitization."""
    now = datetime.now(timezone.utc)
    lat_r = _round_privacy_coord(payload.lat)
    lon_r = _round_privacy_coord(payload.lon)
    target_coord = Coordinate(lat=lat_r, lon=lon_r)

    clean_road = html.escape(payload.road_name.strip()) if payload.road_name else None
    clean_desc = html.escape(payload.description.strip()) if payload.description else None

    stmt = select(CrowdsourcedReport).where(
        CrowdsourcedReport.category == payload.category.value,
        CrowdsourcedReport.expires_at > now,
        CrowdsourcedReport.status != ModerationStatus.REJECTED.value,
    )
    existing_rows = (await session.execute(stmt)).scalars().all()

    for existing in existing_rows:
        dist = haversine_meters(
            target_coord,
            Coordinate(lat=existing.lat_rounded, lon=existing.lon_rounded),
        )
        if dist <= DUPLICATE_RADIUS_METERS:
            existing.corroboration_count += 1
            existing.confidence_score = min(0.85, existing.confidence_score + 0.15)
            existing.expires_at = max(
                _ensure_utc(existing.expires_at),
                now + timedelta(hours=DEFAULT_REPORT_TTL_HOURS),
            )
            if existing.corroboration_count >= 3 and existing.status == ModerationStatus.UNVERIFIED.value:
                existing.status = ModerationStatus.CORROBORATED.value
            await session.commit()
            await session.refresh(existing)
            return (
                _to_item(existing),
                True,
                f"Corroborated existing report ({existing.corroboration_count} user confirmations).",
            )

    new_row = CrowdsourcedReport(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        category=payload.category.value,
        lat_rounded=lat_r,
        lon_rounded=lon_r,
        road_name=clean_road,
        description=clean_desc,
        status=ModerationStatus.UNVERIFIED.value,
        confidence_score=0.35,
        corroboration_count=1,
        created_at=now,
        expires_at=now + timedelta(hours=DEFAULT_REPORT_TTL_HOURS),
    )
    session.add(new_row)
    await session.commit()
    await session.refresh(new_row)
    return (
        _to_item(new_row),
        False,
        "Submitted as unverified user report (coordinates rounded for privacy).",
    )


async def list_active_reports(
    session: AsyncSession,
    include_rejected: bool = False,
) -> list[CrowdsourcedReportItem]:
    now = datetime.now(timezone.utc)
    stmt = select(CrowdsourcedReport).where(CrowdsourcedReport.expires_at > now)
    if not include_rejected:
        stmt = stmt.where(CrowdsourcedReport.status != ModerationStatus.REJECTED.value)
    stmt = stmt.order_by(CrowdsourcedReport.created_at.desc())
    rows = (await session.execute(stmt)).scalars().all()
    return [_to_item(r) for r in rows]


async def moderate_report(
    session: AsyncSession,
    report_id: str,
    new_status: ModerationStatus,
    reason: Optional[str] = None,
) -> Optional[CrowdsourcedReportItem]:
    row = await session.get(CrowdsourcedReport, report_id)
    if row is None:
        return None
    row.status = new_status.value
    row.moderation_reason = html.escape(reason.strip()) if reason else None
    if new_status == ModerationStatus.APPROVED:
        row.confidence_score = max(row.confidence_score, 0.80)
    elif new_status == ModerationStatus.REJECTED:
        row.confidence_score = 0.0
    await session.commit()
    await session.refresh(row)
    return _to_item(row)
