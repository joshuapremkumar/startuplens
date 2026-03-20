"""
StartupLens — Due Diligence Orchestration Service.

Coordinates the full pipeline:
Research → Analysis → PII Filter → Report Build → Hash → Anchor

In-memory store for Phase 1 (replace with PostgreSQL in Phase 2).
"""

import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from models.schemas import (
    DiligenceReport,
    ReportStatus,
    AnchorStatus,
)
from services.research_service import ResearchService
from services.ai_service import AIAnalysisService
from services.anchor_service import AnchorService, compute_report_hash
from config import get_settings

logger = logging.getLogger("startuplens.diligence")
settings = get_settings()

# ── In-memory report store (Phase 1) ──────────────────────────────────────────
# Replace with PostgreSQL + Prisma ORM in Phase 2
_report_store: dict[str, DiligenceReport] = {}


class DiligenceService:
    """
    Main orchestrator — coordinates all agents in sequence.

    Pipeline:
    1. ResearchService (Tavily + SSRF guard + sanitizer)
    2. AIAnalysisService (LLM + role-pinned prompt + PII filter)
    3. Report assembly with source citations
    4. Canonical hash computation (RFC 8785)
    5. AnchorService (mock Bitcoin OP_RETURN)
    """

    def __init__(self):
        self._research = ResearchService()
        self._ai = AIAnalysisService()
        self._anchor = AnchorService(mock_mode=settings.btc_mock_mode)

    async def create_report(
        self,
        startup_name: str,
        startup_url: Optional[str] = None,
    ) -> DiligenceReport:
        """
        Initialize a new report and start the pipeline asynchronously.

        Returns the report immediately with PENDING status.
        Use get_report() to poll for completion.
        """
        report = DiligenceReport(
            startup_name=startup_name,
            startup_url=startup_url,
            status=ReportStatus.PENDING,
        )
        _report_store[str(report.id)] = report

        logger.info({
            "event": "report_created",
            "report_id": str(report.id),
            "startup": startup_name,
        })

        return report

    async def run_pipeline(self, report_id: UUID) -> DiligenceReport:
        """
        Execute the full due diligence pipeline for a report.

        This is the main orchestration method — runs synchronously for Phase 1.
        Phase 2: move to BullMQ background worker.
        """
        report = _report_store.get(str(report_id))
        if not report:
            raise ValueError(f"Report {report_id} not found.")

        # Mark as running
        report.status = ReportStatus.RUNNING
        _report_store[str(report_id)] = report

        try:
            # ── Step 1: Research (Tavily + security pipeline) ──────────────
            logger.info({"event": "pipeline_step", "step": "research", "report_id": str(report_id)})
            citations, section_content = await self._research.research_startup(
                startup_name=report.startup_name,
                startup_url=report.startup_url,
            )

            # ── Step 2: AI Analysis (LLM + role-pinned + PII filter) ────────
            logger.info({"event": "pipeline_step", "step": "analysis", "report_id": str(report_id)})
            sections, scores, summary = await self._ai.analyze(
                startup_name=report.startup_name,
                section_content=section_content,
                citations=citations,
            )

            # ── Step 3: Assemble report ─────────────────────────────────────
            report.sections = sections
            report.scores = scores
            report.all_sources = citations
            report.status = ReportStatus.COMPLETED
            report.completed_at = datetime.utcnow()

            # ── Step 4: Compute canonical hash (RFC 8785) — RISK-02 ─────────
            # Hash is computed on the finalized, immutable report dict
            report_dict = _report_to_hashable_dict(report)
            pre_anchor_hash = compute_report_hash(report_dict)

            logger.info({
                "event": "report_hash_computed",
                "report_id": str(report_id),
                "hash": pre_anchor_hash,
            })

            # ── Step 5: Bitcoin anchor ──────────────────────────────────────
            logger.info({"event": "pipeline_step", "step": "anchor", "report_id": str(report_id)})
            anchor_proof = await self._anchor.anchor_report(
                report_id=report_id,
                report_dict=report_dict,
                pre_anchor_hash=pre_anchor_hash,
            )
            report.anchor = anchor_proof

            # Persist final state
            _report_store[str(report_id)] = report

            logger.info({
                "event": "pipeline_complete",
                "report_id": str(report_id),
                "status": report.status,
                "anchor_status": anchor_proof.status,
                "overall_score": scores.overall,
            })

        except Exception as e:
            report.status = ReportStatus.FAILED
            report.error = str(e)
            _report_store[str(report_id)] = report
            logger.error({
                "event": "pipeline_failed",
                "report_id": str(report_id),
                "error": str(e),
            })

        return report

    def get_report(self, report_id: UUID) -> Optional[DiligenceReport]:
        """Retrieve a report by ID from the in-memory store."""
        return _report_store.get(str(report_id))

    def list_reports(self, limit: int = 20) -> list[DiligenceReport]:
        """List all reports, most recent first."""
        reports = list(_report_store.values())
        reports.sort(key=lambda r: r.created_at, reverse=True)
        return reports[:limit]


def _report_to_hashable_dict(report: DiligenceReport) -> dict:
    """
    Convert report to a hashable dict excluding mutable/runtime fields.

    Only includes fields that constitute the 'content' of the report
    for anchoring purposes. Timestamps are included as ISO strings.
    """
    return {
        "id": str(report.id),
        "startup_name": report.startup_name,
        "startup_url": report.startup_url,
        "sections": [
            {
                "title": s.title,
                "content": s.content,
                "confidence_score": s.confidence_score,
                "citations": [
                    {
                        "url": c.url,
                        "title": c.title,
                        "confidence_score": c.confidence_score,
                    }
                    for c in s.citations
                ],
            }
            for s in report.sections
        ],
        "scores": {
            "team": report.scores.team if report.scores else 0,
            "market": report.scores.market if report.scores else 0,
            "product": report.scores.product if report.scores else 0,
            "financials": report.scores.financials if report.scores else 0,
            "legal": report.scores.legal if report.scores else 0,
            "sentiment": report.scores.sentiment if report.scores else 0,
        },
        "completed_at": report.completed_at.isoformat() if report.completed_at else None,
    }
