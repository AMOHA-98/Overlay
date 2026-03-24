from pydantic import BaseModel

from overlay.domain.enums import CheckabilityLabel
from overlay.domain.models import ClaimAnalysis, RetrievalPlan, VerdictDecision
from overlay.providers.llm.base import LLMClient
from overlay.services.verification import VerificationService
from overlay.storage.repository import ClaimRepository


class AnalysisResult(BaseModel):
    claim_id: str
    claim: ClaimAnalysis
    retrieval_plan: RetrievalPlan | None = None
    verdict: VerdictDecision | None = None


class AnalysisService:
    def __init__(
        self,
        llm_client: LLMClient,
        verification_service: VerificationService,
        claim_repository: ClaimRepository,
    ) -> None:
        self._llm_client = llm_client
        self._verification_service = verification_service
        self._claim_repository = claim_repository

    def analyze(
        self,
        *,
        text: str,
        speaker: str | None,
        verify: bool,
        retrieval_provider: str | None,
        session_id: str | None = None,
        chunk_id: str | None = None,
    ) -> list[AnalysisResult]:
        claims = self._llm_client.extract_claims(text, speaker)
        results: list[AnalysisResult] = []
        for claim in claims:
            retrieval_plan = None
            verdict = None
            if verify and claim.checkability_label != CheckabilityLabel.NOT_CHECKABLE:
                retrieval_plan = self._llm_client.plan_retrieval(claim)
                verdict = self._verification_service.verify(claim, retrieval_plan, retrieval_provider)
                verdict = self._llm_client.explain_verdict(claim, verdict)
            claim_id = self._claim_repository.save_analysis(
                claim,
                verdict,
                session_id=session_id,
                chunk_id=chunk_id,
            )
            results.append(
                AnalysisResult(
                    claim_id=claim_id,
                    claim=claim,
                    retrieval_plan=retrieval_plan,
                    verdict=verdict,
                )
            )
        return results
