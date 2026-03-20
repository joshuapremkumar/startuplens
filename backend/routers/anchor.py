"""
StartupLens — Bitcoin Anchor Router.

Endpoints:
  GET  /api/v1/anchor/{report_id}/proof  — Get anchor proof for a report
  POST /api/v1/anchor/verify             — Verify a txid against a report hash
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException

from models.schemas import AnchorResponse, ErrorResponse
from services.anchor_service import AnchorService
from services.diligence_service import DiligenceService
from config import get_settings

router = APIRouter()
logger = logging.getLogger("startuplens.router.anchor")
settings = get_settings()

_service = DiligenceService()
_anchor = AnchorService(mock_mode=settings.btc_mock_mode)


@router.get(
    "/anchor/{report_id}/proof",
    response_model=AnchorResponse,
    summary="Get Bitcoin anchor proof for a report",
    responses={404: {"model": ErrorResponse}, 400: {"model": ErrorResponse}},
)
async def get_anchor_proof(report_id: UUID):
    """
    Retrieve the Bitcoin anchor proof for a finalized report.

    Returns:
    - report_hash (SHA-256 of canonical report JSON)
    - txid (Bitcoin transaction ID)
    - block_height
    - merkle_proof
    - explorer_url (mempool.space link)
    - is_mock flag (Phase 1)
    """
    report = _service.get_report(report_id)
    if not report:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": f"Report {report_id} not found."},
        )

    if not report.anchor:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "ANCHOR_NOT_READY",
                "message": "Report has not been anchored yet. Ensure report status is 'completed'.",
            },
        )

    return AnchorResponse(
        data=report.anchor,
        meta={
            "report_id": str(report_id),
            "startup_name": report.startup_name,
            "note": "Phase 1 mock anchor. Real OP_RETURN in Phase 2." if report.anchor.is_mock else "Live Bitcoin anchor.",
        },
    )


@router.post(
    "/anchor/verify",
    summary="Verify a Bitcoin anchor txid against a report hash",
    responses={400: {"model": ErrorResponse}},
)
async def verify_anchor(txid: str, expected_hash: str):
    """
    Verify that a Bitcoin txid contains the expected report hash.

    Useful for independent verification without accessing the StartupLens platform.
    """
    if len(txid) != 64 or not all(c in "0123456789abcdefABCDEF" for c in txid):
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_TXID", "message": "txid must be a 64-character hex string."},
        )

    if len(expected_hash) != 64:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_HASH", "message": "expected_hash must be a 64-character SHA-256 hex string."},
        )

    result = await _anchor.verify_anchor(txid=txid, expected_hash=expected_hash)

    return {"data": result}
