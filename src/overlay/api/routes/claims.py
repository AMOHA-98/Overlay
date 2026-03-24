from fastapi import APIRouter, Depends, HTTPException

from overlay.api.dependencies import get_analysis_service, get_claim_repository
from overlay.api.schemas.claims import AnalyzeClaimsRequest, AnalyzeClaimsResponse, ClaimResponse, EvidenceSourceResponse, VerdictResponse
from overlay.services.analysis import AnalysisResult, AnalysisService
from overlay.storage.repository import ClaimRepository

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post("/analyze", response_model=AnalyzeClaimsResponse)
def analyze_claims(
    payload: AnalyzeClaimsRequest,
    analysis_service: AnalysisService = Depends(get_analysis_service),
) -> AnalyzeClaimsResponse:
    results = analysis_service.analyze(
        text=payload.text,
        speaker=payload.speaker,
        verify=payload.verify,
        retrieval_provider=payload.retrieval_provider,
        session_id=payload.session_id,
        chunk_id=payload.chunk_id,
    )
    claims = [_build_claim_response(result) for result in results]
    return AnalyzeClaimsResponse(claims=claims, count=len(claims))


@router.get("/{claim_id}", response_model=ClaimResponse)
def get_claim(
    claim_id: str,
    repository: ClaimRepository = Depends(get_claim_repository),
) -> ClaimResponse:
    record = repository.get_claim(claim_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Claim not found.")
    sources = [
        EvidenceSourceResponse(
            provider=link.source.provider,
            source_type=link.source.source_type,
            title=link.source.title,
            url=link.source.url,
            snippet=link.source.snippet,
            publisher=link.source.publisher,
            quality_score=link.source.quality_score,
            stance=link.source.stance,
        )
        for link in record.source_links
    ]
    verdict = None
    if record.verdict is not None:
        verdict = VerdictResponse(
            internal_verdict=record.verdict.internal_verdict,
            public_verdict=record.verdict.public_verdict,
            confidence=record.verdict.confidence,
            reason_short=record.verdict.reason_short,
            reason_long=record.verdict.reason_long,
            retrieval_strategy=record.retrieval_strategy,
            sources=sources,
        )
    return ClaimResponse(
        claim_id=record.id,
        raw_text=record.raw_text,
        normalized_text=record.normalized_text,
        speaker=record.speaker,
        claim_type=record.claim_type,
        checkability_label=record.checkability_label,
        checkability_score=record.checkability_score,
        importance_label=record.importance_label,
        importance_score=record.importance_score,
        retrieval_queries=[],
        verdict=verdict,
    )


def _build_claim_response(result: AnalysisResult) -> ClaimResponse:
    verdict = None
    if result.verdict is not None:
        verdict = VerdictResponse(
            internal_verdict=result.verdict.internal_verdict,
            public_verdict=result.verdict.public_verdict,
            confidence=result.verdict.confidence,
            reason_short=result.verdict.reason_short,
            reason_long=result.verdict.reason_long,
            retrieval_strategy=result.verdict.retrieval_strategy,
            sources=[
                EvidenceSourceResponse(
                    provider=source.provider,
                    source_type=source.source_type,
                    title=source.title,
                    url=source.url,
                    snippet=source.snippet,
                    publisher=source.publisher,
                    quality_score=source.quality_score,
                    stance=source.stance,
                )
                for source in result.verdict.sources
            ],
        )
    return ClaimResponse(
        claim_id=result.claim_id,
        raw_text=result.claim.raw_text,
        normalized_text=result.claim.normalized_text,
        speaker=result.claim.speaker,
        claim_type=result.claim.claim_type,
        checkability_label=result.claim.checkability_label,
        checkability_score=result.claim.checkability_score,
        importance_label=result.claim.importance_label,
        importance_score=result.claim.importance_score,
        retrieval_queries=result.retrieval_plan.queries if result.retrieval_plan else [],
        verdict=verdict,
    )
