from typing import Protocol

from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan


class RetrievalProvider(Protocol):
    name: str

    def is_available(self) -> bool:
        ...

    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        ...
