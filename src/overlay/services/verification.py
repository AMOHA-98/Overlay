from dataclasses import dataclass

from overlay.domain.enums import CheckabilityLabel, EvidenceStance, ImportanceLabel, InternalVerdict, PublicVerdict
from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan, VerdictDecision
from overlay.providers.errors import ProviderError
from overlay.providers.retrieval.base import RetrievalProvider


@dataclass
class RetrievalRegistry:
    providers: dict[str, RetrievalProvider]
    default_provider: str

    def get(self, name: str | None = None) -> RetrievalProvider:
        provider_name = name or self.default_provider
        return self.providers[provider_name]

    def has(self, name: str) -> bool:
        return name in self.providers and self.providers[name].is_available()


class VerificationService:
    def __init__(self, retrieval_registry: RetrievalRegistry) -> None:
        self._retrieval_registry = retrieval_registry

    def verify(self, claim: ClaimAnalysis, plan: RetrievalPlan, provider_name: str | None = None) -> VerdictDecision:
        if claim.checkability_label == CheckabilityLabel.NOT_CHECKABLE:
            return VerdictDecision(
                internal_verdict=InternalVerdict.NOT_CHECKABLE,
                confidence=0.1,
                reason_short="The utterance is rhetorical or too vague to verify as stated.",
                retrieval_strategy="suppressed",
            )

        primary_name = provider_name or self._retrieval_registry.default_provider
        primary_sources = self._search_with_provider(primary_name, claim, plan)
        verdict = self._decide(primary_sources, primary_name)

        if self._should_escalate(claim, verdict) and primary_name != "parallel_search" and self._retrieval_registry.has("parallel_search"):
            secondary_sources = self._search_with_provider("parallel_search", claim, plan)
            if secondary_sources:
                verdict = self._decide(primary_sources + secondary_sources, f"{primary_name}->parallel_search")

        return verdict

    def _search_with_provider(
        self,
        provider_name: str,
        claim: ClaimAnalysis,
        plan: RetrievalPlan,
    ) -> list[EvidenceSource]:
        provider = self._retrieval_registry.get(provider_name)
        try:
            return provider.search(plan, claim)
        except ProviderError:
            return []

    def _decide(self, sources: list[EvidenceSource], retrieval_strategy: str) -> VerdictDecision:
        if not sources:
            return VerdictDecision(
                internal_verdict=InternalVerdict.INSUFFICIENT_EVIDENCE,
                public_verdict=PublicVerdict.CONTESTED,
                confidence=0.25,
                reason_short="The system could not gather enough source material to verify the claim reliably.",
                reason_long="No usable evidence was retrieved from the configured providers.",
                retrieval_strategy=retrieval_strategy,
                sources=[],
            )

        supports = sum(source.stance == EvidenceStance.SUPPORTS for source in sources)
        contradicts = sum(source.stance == EvidenceStance.CONTRADICTS for source in sources)
        context = sum(source.stance in {EvidenceStance.MIXED, EvidenceStance.CONTEXT, EvidenceStance.UNKNOWN} for source in sources)
        quality = sum(source.quality_score for source in sources) / len(sources)

        if supports and not contradicts and not context:
            return VerdictDecision(
                internal_verdict=InternalVerdict.SUPPORTED,
                public_verdict=PublicVerdict.CORRECT,
                confidence=min(0.95, 0.65 + (quality * 0.3)),
                reason_short="Retrieved evidence supports the claim.",
                reason_long="The highest-quality retrieved sources align with the claim.",
                retrieval_strategy=retrieval_strategy,
                sources=sources,
            )
        if contradicts and not supports:
            return VerdictDecision(
                internal_verdict=InternalVerdict.CONTRADICTED,
                public_verdict=PublicVerdict.NOT_TRUE,
                confidence=min(0.95, 0.65 + (quality * 0.3)),
                reason_short="Retrieved evidence contradicts the claim.",
                reason_long="The best available retrieved sources do not support the quoted statement.",
                retrieval_strategy=retrieval_strategy,
                sources=sources,
            )
        if supports and contradicts:
            return VerdictDecision(
                internal_verdict=InternalVerdict.MIXED_EVIDENCE,
                public_verdict=PublicVerdict.CONTESTED,
                confidence=0.55,
                reason_short="Sources disagree or use different baselines, so the claim is contested.",
                reason_long="Evidence was mixed across the retrieved source set.",
                retrieval_strategy=retrieval_strategy,
                sources=sources,
            )
        return VerdictDecision(
            internal_verdict=InternalVerdict.MISLEADING_NEEDS_CONTEXT,
            public_verdict=PublicVerdict.CONTESTED,
            confidence=0.48,
            reason_short="The claim depends on context or a more precise metric than stated.",
            reason_long="Retrieved material suggests the statement is too broad or incomplete as phrased.",
            retrieval_strategy=retrieval_strategy,
            sources=sources,
        )

    def _should_escalate(self, claim: ClaimAnalysis, verdict: VerdictDecision) -> bool:
        return (
            claim.importance_label == ImportanceLabel.MAJOR
            and verdict.internal_verdict in {
                InternalVerdict.MIXED_EVIDENCE,
                InternalVerdict.MISLEADING_NEEDS_CONTEXT,
                InternalVerdict.INSUFFICIENT_EVIDENCE,
            }
        )
