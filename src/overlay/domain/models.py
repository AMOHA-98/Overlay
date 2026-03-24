from datetime import UTC, datetime

from pydantic import BaseModel, Field

from overlay.domain.enums import (
    CheckabilityLabel,
    ClaimType,
    EvidenceStance,
    ImportanceLabel,
    InternalVerdict,
    PublicVerdict,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


class ClaimAnalysis(BaseModel):
    raw_text: str
    normalized_text: str
    speaker: str | None = None
    claim_type: ClaimType = ClaimType.GENERAL_FACTUAL
    checkability_label: CheckabilityLabel
    checkability_score: float = Field(ge=0.0, le=1.0)
    importance_label: ImportanceLabel
    importance_score: float = Field(ge=0.0, le=1.0)


class RetrievalPlan(BaseModel):
    queries: list[str]
    strategy: str
    rationale: str | None = None


class EvidenceSource(BaseModel):
    provider: str
    source_type: str
    title: str
    url: str
    snippet: str
    publisher: str | None = None
    published_at: datetime | None = None
    retrieved_at: datetime = Field(default_factory=utc_now)
    quality_score: float = Field(default=0.5, ge=0.0, le=1.0)
    stance: EvidenceStance = EvidenceStance.UNKNOWN


class VerdictDecision(BaseModel):
    internal_verdict: InternalVerdict
    public_verdict: PublicVerdict | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    reason_short: str
    reason_long: str | None = None
    retrieval_strategy: str = "not_run"
    sources: list[EvidenceSource] = Field(default_factory=list)


class SessionEvent(BaseModel):
    cursor: int
    event_type: str
    session_id: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class TranscriptionResult(BaseModel):
    text: str
    provider: str
    latency_hint: str = "near_real_time"
    language: str = "en"
