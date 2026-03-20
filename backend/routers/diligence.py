"""
StartupLens — Due Diligence Router.

Endpoints:
  POST /api/v1/reports          — Trigger new due diligence report
  GET  /api/v1/reports          — List all reports
  GET  /api/v1/reports/{id}     — Get report by ID
  GET  /api/v1/reports/{id}/sources — Get sources for a report
"""

import asyncio
import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, BackgroundTasks
from slowapi import Limiter
from slowapi.util import get_remote_address

from models.schemas import (
    DiligenceRequest,
    DiligenceResponse,
    DiligenceReport,
    ErrorResponse,
    ReportStatus,
)
from services.diligence_service import DiligenceService

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)
logger = logging.getLogger("startuplens.router.diligence")

# Singleton service (Phase 1 in-memory store)
_service = DiligenceService()


@router.post(
    "/reports",
    response_model=DiligenceResponse,
    status_code=202,
    summary="Trigger new due diligence report",
    responses={422: {"model": ErrorResponse}, 429: {"description": "Rate limit exceeded"}},
)
@limiter.limit("10/minute")
async def create_report(
    request: Request,
    payload: DiligenceRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger a new due diligence report for a startup.

    - Validates and sanitizes input (RISK-01 prompt injection guard)
    - Starts the research + AI pipeline in the background
    - Returns immediately with PENDING report + report ID
    """
    # Create the report record
    report = await _service.create_report(
        startup_name=payload.startup_name,
        startup_url=payload.startup_url,
    )

    # Run pipeline as background task (non-blocking for Phase 1)
    background_tasks.add_task(_service.run_pipeline, report.id)

    logger.info({
        "event": "report_triggered",
        "report_id": str(report.id),
        "startup": payload.startup_name,
    })

    return DiligenceResponse(
        data=report,
        meta={
            "message": "Report generation started. Poll GET /api/v1/reports/{id} for status.",
            "poll_interval_ms": 3000,
        },
    )


@router.get(
    "/reports",
    response_model=list[DiligenceReport],
    summary="List all reports",
)
async def list_reports(limit: int = 20):
    """List all due diligence reports, most recent first."""
    return _service.list_reports(limit=min(limit, 50))


@router.get(
    "/reports/{report_id}",
    response_model=DiligenceResponse,
    summary="Get report by ID",
    responses={404: {"model": ErrorResponse}},
)
async def get_report(report_id: UUID):
    """
    Retrieve a due diligence report by ID.

    Poll this endpoint to check report status:
    - pending → running → completed | failed
    """
    report = _service.get_report(report_id)
    if not report:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": f"Report {report_id} not found."},
        )

    return DiligenceResponse(
        data=report,
        meta={"status": report.status},
    )


@router.get(
    "/reports/{report_id}/sources",
    summary="Get all sources for a report",
    responses={404: {"model": ErrorResponse}},
)
async def get_report_sources(report_id: UUID):
    """
    Return all source citations for a report.
    Each source includes URL, title, confidence score, and verification status.
    """
    report = _service.get_report(report_id)
    if not report:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": f"Report {report_id} not found."},
        )

    return {
        "data": {
            "report_id": str(report_id),
            "startup_name": report.startup_name,
            "sources": [s.model_dump() for s in report.all_sources],
            "total": len(report.all_sources),
        }
    }
