"""Crowdsourced incident reporting, moderation, and NLP official advisory parsing endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_live_manager
from app.database.session import get_db_session
from app.ml.nlp_advisory import parse_traffic_advisory
from app.schemas.common import DataProvenance, ProvenanceMetadata
from app.schemas.ml import AdvisoryParseRequest, AdvisoryParseResponse
from app.schemas.reports import (
    CrowdsourcedReportCreate,
    CrowdsourcedReportItem,
    CrowdsourcedReportListResponse,
    CrowdsourcedReportResponse,
    ModerationActionRequest,
)
from app.services.crowdsource import list_active_reports, moderate_report, submit_report
from app.traffic.polling import LiveTrafficManager

router = APIRouter(prefix="/incidents", tags=["Incidents & Crowdsourcing"])


def _user_report_meta() -> ProvenanceMetadata:
    return ProvenanceMetadata(
        mode="crowdsourced",
        provenance=DataProvenance.USER_UNVERIFIED,
        is_simulated=False,
        is_stale=False,
        label="Unverified User Reports",
        last_refreshed_at=datetime.now(timezone.utc),
        warning="User-submitted reports are unverified until corroborated or approved by moderation.",
    )


@router.post("/report", response_model=CrowdsourcedReportResponse, status_code=status.HTTP_201_CREATED)
async def create_crowdsourced_report(
    payload: CrowdsourcedReportCreate,
    db: AsyncSession = Depends(get_db_session),
    live_manager: LiveTrafficManager = Depends(get_live_manager),
) -> CrowdsourcedReportResponse:
    item, merged, message = await submit_report(db, payload)
    await live_manager.broadcast_incident(
        {
            "type": "crowdsourced_report",
            "report": item.model_dump(mode="json"),
            "merged": merged,
        }
    )
    return CrowdsourcedReportResponse(
        report=item,
        merged_with_existing=merged,
        message=message,
        metadata=_user_report_meta(),
    )


@router.get("/reports", response_model=CrowdsourcedReportListResponse)
async def get_crowdsourced_reports(
    include_rejected: bool = False,
    db: AsyncSession = Depends(get_db_session),
) -> CrowdsourcedReportListResponse:
    items = await list_active_reports(db, include_rejected=include_rejected)
    return CrowdsourcedReportListResponse(reports=items, metadata=_user_report_meta())


@router.patch("/reports/{report_id}/moderate", response_model=CrowdsourcedReportItem)
async def moderate_crowdsourced_report(
    report_id: str,
    payload: ModerationActionRequest,
    db: AsyncSession = Depends(get_db_session),
) -> CrowdsourcedReportItem:
    updated = await moderate_report(db, report_id, payload.status, payload.reason)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found")
    return updated


@router.post("/advisory/parse", response_model=AdvisoryParseResponse)
async def parse_advisory_text(payload: AdvisoryParseRequest) -> AdvisoryParseResponse:
    parsed = parse_traffic_advisory(payload.raw_text, payload.source_name)
    return AdvisoryParseResponse(
        parsed=parsed,
        metadata=ProvenanceMetadata(
            mode="nlp",
            provenance=DataProvenance.LIVE_VERIFIED,
            is_simulated=False,
            is_stale=False,
            label="NLP Advisory Extraction",
            last_refreshed_at=datetime.now(timezone.utc),
        ),
    )
