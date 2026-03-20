"""
StartupLens — Pydantic schemas (request/response contracts).

All public API shapes are defined here — strict typing enforced.
"""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator, HttpUrl


# ── Enums ─────────────────────────────────────────────────────────────────────

class ReportStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SourceType(str, Enum):
    WEB = "web"
    SEC_EDGAR = "sec_edgar"
    CRUNCHBASE = "crunchbase"
    NEWS = "news"
    INFERRED = "inferred"


class AnchorStatus(str, Enum):
    PENDING = "pending"
    ANCHORED = "anchored"
    FAILED = "failed"
    MOCK = "mock"


# ── Source Attribution (F-02) ─────────────────────────────────────────────────

class SourceCitation(BaseModel):
    """Single source with full attribution — F-02 requirement."""
    url: str
    title: str
    snippet: str
    source_type: SourceType = SourceType.WEB
    confidence_score: float = Field(
        ge=0.0, le=100.0,
        description="Source quality score 0–100"
    )
    retrieved_at: datetime = Field(default_factory=datetime.utcnow)
    is_verified: bool = False


# ── Report sections ───────────────────────────────────────────────────────────

class ReportSection(BaseModel):
    """A single section of the due diligence report with citations."""
    title: str
    content: str
    citations: list[SourceCitation] = []
    confidence_score: float = Field(ge=0.0, le=100.0, default=0.0)


class DiligenceScores(BaseModel):
    """Six-dimension scoring (Agent Builder spec)."""
    team: float = Field(ge=0.0, le=100.0, default=0.0)
    market: float = Field(ge=0.0, le=100.0, default=0.0)
    product: float = Field(ge=0.0, le=100.0, default=0.0)
    financials: float = Field(ge=0.0, le=100.0, default=0.0)
    legal: float = Field(ge=0.0, le=100.0, default=0.0)
    sentiment: float = Field(ge=0.0, le=100.0, default=0.0)

    @property
    def overall(self) -> float:
        """Weighted average across all dimensions."""
        weights = {
            "team": 0.25,
            "market": 0.20,
            "product": 0.20,
            "financials": 0.15,
            "legal": 0.10,
            "sentiment": 0.10,
        }
        return round(
            sum(getattr(self, k) * w for k, w in weights.items()), 2
        )


# ── Bitcoin Anchor (F-03) ─────────────────────────────────────────────────────

class AnchorProof(BaseModel):
    """Bitcoin anchor proof — F-03 requirement."""
    report_hash: str = Field(description="SHA-256 of canonical report JSON (RFC 8785)")
    txid: Optional[str] = None
    block_height: Optional[int] = None
    merkle_proof: Optional[str] = None
    status: AnchorStatus = AnchorStatus.PENDING
    anchored_at: Optional[datetime] = None
    is_mock: bool = True
    explorer_url: Optional[str] = None


# ── Full Report ───────────────────────────────────────────────────────────────

class DiligenceReport(BaseModel):
    """Complete due diligence report — F-01 requirement."""
    id: UUID = Field(default_factory=uuid4)
    startup_name: str
    startup_url: Optional[str] = None
    status: ReportStatus = ReportStatus.PENDING
    scores: Optional[DiligenceScores] = None
    sections: list[ReportSection] = []
    all_sources: list[SourceCitation] = []
    anchor: Optional[AnchorProof] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


# ── Request / Response models ─────────────────────────────────────────────────

class DiligenceRequest(BaseModel):
    """POST /api/v1/reports — trigger new due diligence."""
    startup_name: str = Field(
        min_length=2,
        max_length=200,
        description="Startup name or domain URL",
        examples=["Stripe", "https://stripe.com"],
    )
    startup_url: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Optional startup website URL",
    )

    @field_validator("startup_name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        """Strip dangerous characters — RISK-01 prompt injection guard."""
        # Remove prompt injection patterns
        dangerous_patterns = [
            r"ignore\s+(previous|all|above)\s+instructions?",
            r"system\s*prompt",
            r"<\s*/?script",
            r"javascript:",
        ]
        lower = v.lower()
        for pattern in dangerous_patterns:
            if re.search(pattern, lower):
                raise ValueError("Invalid input detected.")
        # Strip leading/trailing whitespace and limit characters
        cleaned = re.sub(r"[^\w\s\-./:()+&,@]", "", v).strip()
        if len(cleaned) < 2:
            raise ValueError("Startup name too short after sanitization.")
        return cleaned

    @field_validator("startup_url")
    @classmethod
    def validate_url(cls, v: Optional[str]) -> Optional[str]:
        """Basic URL format check — full SSRF blocking is in security layer."""
        if v is None:
            return v
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v.strip()


class DiligenceResponse(BaseModel):
    """Standard API response envelope — RFC 7807 compatible."""
    data: DiligenceReport
    meta: dict = Field(default_factory=dict)


class AnchorRequest(BaseModel):
    """POST /api/v1/anchor — anchor a report to Bitcoin."""
    report_id: UUID


class AnchorResponse(BaseModel):
    """Response for anchor endpoints."""
    data: AnchorProof
    meta: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    """RFC 7807 error envelope."""
    error: dict = Field(
        examples=[{"code": "NOT_FOUND", "message": "Report not found."}]
    )
