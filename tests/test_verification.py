from overlay.domain.enums import CheckabilityLabel, ClaimType, EvidenceStance, ImportanceLabel, InternalVerdict, PublicVerdict
from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan
from overlay.providers.errors import ProviderError
from overlay.services.verification import RetrievalRegistry, VerificationService


class FakeProvider:
    def __init__(self, name: str, sources: list[EvidenceSource]) -> None:
        self.name = name
        self._sources = sources

    def is_available(self) -> bool:
        return True

    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        return self._sources


class ErrorProvider(FakeProvider):
    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        raise ProviderError("provider failure")


def build_claim() -> ClaimAnalysis:
    return ClaimAnalysis(
        raw_text="Crime is up this year",
        normalized_text="Crime is up this year",
        claim_type=ClaimType.GENERAL_FACTUAL,
        checkability_label=CheckabilityLabel.PARTLY_CHECKABLE,
        checkability_score=0.58,
        importance_label=ImportanceLabel.MAJOR,
        importance_score=0.86,
    )


def build_source(provider: str, stance: EvidenceStance, quality: float = 0.8) -> EvidenceSource:
    return EvidenceSource(
        provider=provider,
        source_type="web",
        title=f"{provider} source",
        url=f"https://example.com/{provider}",
        snippet="Evidence snippet",
        quality_score=quality,
        stance=stance,
    )


def test_verification_escalates_to_parallel_for_major_ambiguous_claim():
    registry = RetrievalRegistry(
        providers={
            "mock": FakeProvider("mock", [build_source("mock", EvidenceStance.CONTEXT)]),
            "parallel_search": FakeProvider("parallel_search", [build_source("parallel_search", EvidenceStance.SUPPORTS)]),
        },
        default_provider="mock",
    )
    service = VerificationService(registry)

    verdict = service.verify(
        build_claim(),
        RetrievalPlan(queries=["crime is up this year"], strategy="single_pass_web_search"),
    )

    assert verdict.retrieval_strategy == "mock->parallel_search"
    assert verdict.internal_verdict == InternalVerdict.MISLEADING_NEEDS_CONTEXT
    assert len(verdict.sources) == 2


def test_verification_returns_insufficient_evidence_without_sources():
    registry = RetrievalRegistry(
        providers={"mock": FakeProvider("mock", [])},
        default_provider="mock",
    )
    service = VerificationService(registry)

    verdict = service.verify(
        build_claim(),
        RetrievalPlan(queries=["crime is up this year"], strategy="single_pass_web_search"),
    )

    assert verdict.internal_verdict == InternalVerdict.INSUFFICIENT_EVIDENCE
    assert verdict.public_verdict == PublicVerdict.CONTESTED


def test_verification_returns_mixed_evidence_when_sources_conflict():
    registry = RetrievalRegistry(
        providers={
            "mock": FakeProvider(
                "mock",
                [
                    build_source("mock", EvidenceStance.SUPPORTS),
                    build_source("mock-2", EvidenceStance.CONTRADICTS),
                ],
            )
        },
        default_provider="mock",
    )
    service = VerificationService(registry)

    verdict = service.verify(
        build_claim(),
        RetrievalPlan(queries=["crime is up this year"], strategy="single_pass_web_search"),
    )

    assert verdict.internal_verdict == InternalVerdict.MIXED_EVIDENCE


def test_verification_handles_provider_errors_as_empty_evidence():
    registry = RetrievalRegistry(
        providers={"mock": ErrorProvider("mock", [])},
        default_provider="mock",
    )
    service = VerificationService(registry)

    verdict = service.verify(
        build_claim(),
        RetrievalPlan(queries=["crime is up this year"], strategy="single_pass_web_search"),
    )

    assert verdict.internal_verdict == InternalVerdict.INSUFFICIENT_EVIDENCE
