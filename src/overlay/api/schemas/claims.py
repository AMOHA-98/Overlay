from pydantic import BaseModel, Field

from overlay.domain.enums import CheckabilityLabel, ClaimType, ImportanceLabel, InternalVerdict, PublicVerdict


class EvidenceSourceResponse(BaseModel):
    provider: str
    source_type: str
    title: str
    url: str
    snippet: str
    publisher: str | None = None
    quality_score: float
    stance: str


class VerdictResponse(BaseModel):
    internal_verdict: InternalVerdict
    public_verdict: PublicVerdict | None = None
    confidence: float
    reason_short: str
    reason_long: str | None = None
    retrieval_strategy: str
    sources: list[EvidenceSourceResponse] = Field(default_factory=list)


class ClaimResponse(BaseModel):
    claim_id: str
    raw_text: str
    normalized_text: str
    speaker: str | None = None
    claim_type: ClaimType
    checkability_label: CheckabilityLabel
    checkability_score: float
    importance_label: ImportanceLabel
    importance_score: float
    retrieval_queries: list[str] = Field(default_factory=list)
    verdict: VerdictResponse | None = None


class AnalyzeClaimsRequest(BaseModel):
    text: str = Field(min_length=1)
    speaker: str | None = None
    verify: bool = True
    retrieval_provider: str | None = None
    session_id: str | None = None
    chunk_id: str | None = None


class AnalyzeClaimsResponse(BaseModel):
    claims: list[ClaimResponse]
    count: int
