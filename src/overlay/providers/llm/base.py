from typing import Protocol

from overlay.domain.models import ClaimAnalysis, RetrievalPlan, VerdictDecision


class LLMClient(Protocol):
    name: str

    def extract_claims(self, text: str, speaker: str | None = None) -> list[ClaimAnalysis]:
        ...

    def plan_retrieval(self, claim: ClaimAnalysis) -> RetrievalPlan:
        ...

    def explain_verdict(self, claim: ClaimAnalysis, verdict: VerdictDecision) -> VerdictDecision:
        ...
