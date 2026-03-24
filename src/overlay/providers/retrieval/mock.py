from overlay.domain.enums import EvidenceStance
from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan


class MockRetrievalProvider:
    name = "mock"

    def is_available(self) -> bool:
        return True

    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        text = f"{claim.raw_text} {claim.normalized_text}".lower()
        if "2 million jobs" in text:
            return [
                EvidenceSource(
                    provider=self.name,
                    source_type="official_stat",
                    title="Labour market overview",
                    url="https://example.com/labour-market-overview",
                    snippet="Official labour data shows employment growth broadly matching the quoted scale.",
                    publisher="Official Statistics Office",
                    quality_score=0.92,
                    stance=EvidenceStance.SUPPORTS,
                )
            ]
        if "violent crime" in text and "40" in text:
            return [
                EvidenceSource(
                    provider=self.name,
                    source_type="official_stat",
                    title="Recorded Crime Bulletin",
                    url="https://example.com/recorded-crime-bulletin",
                    snippet="Recorded violent crime did not rise by 40 percent in the referenced period.",
                    publisher="National Crime Statistics Office",
                    quality_score=0.9,
                    stance=EvidenceStance.CONTRADICTS,
                )
            ]
        if "passed the bill in march" in text or "bill passed in march" in text:
            return [
                EvidenceSource(
                    provider=self.name,
                    source_type="public_record",
                    title="Parliamentary votes record",
                    url="https://example.com/parliamentary-votes-record",
                    snippet="The bill completed passage in March according to the official legislative record.",
                    publisher="Parliament",
                    quality_score=0.88,
                    stance=EvidenceStance.SUPPORTS,
                )
            ]
        if "inflation" in text and ("8" in text or "3" in text):
            return [
                EvidenceSource(
                    provider=self.name,
                    source_type="official_stat",
                    title="Consumer price index release",
                    url="https://example.com/cpi-release",
                    snippet="Inflation fell from around 8 percent to near 3 percent over the cited period.",
                    publisher="Official Statistics Office",
                    quality_score=0.9,
                    stance=EvidenceStance.SUPPORTS,
                )
            ]
        if "crime" in text:
            return [
                EvidenceSource(
                    provider=self.name,
                    source_type="reputable_reporting",
                    title="Crime trend explainer",
                    url="https://example.com/crime-trend-explainer",
                    snippet="Crime trend language depends heavily on the metric and geography used.",
                    publisher="Public Policy Desk",
                    quality_score=0.72,
                    stance=EvidenceStance.CONTEXT,
                )
            ]
        return []
