import httpx

from overlay.core.config import Settings
from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan
from overlay.providers.errors import ProviderError


class ParallelSearchProvider:
    name = "parallel_search"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        return bool(self._settings.parallel_api_key)

    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        if not self.is_available():
            raise ProviderError("PARALLEL_API_KEY is required for Parallel search.")
        headers = {
            "x-api-key": self._settings.parallel_api_key,
            "Content-Type": "application/json",
        }
        body = {
            "objective": claim.normalized_text,
            "search_queries": plan.queries,
            "processor": self._settings.parallel_processor,
            "max_results": 5,
        }
        with httpx.Client(timeout=self._settings.request_timeout_seconds) as client:
            response = client.post(f"{self._settings.parallel_base_url}/v1beta/search", headers=headers, json=body)
        response.raise_for_status()
        payload = response.json()
        results = payload.get("results", [])
        if not isinstance(results, list):
            raise ProviderError("Parallel search returned an unexpected result shape.")
        sources: list[EvidenceSource] = []
        for item in results:
            url = item.get("url")
            title = item.get("title")
            if not url or not title:
                continue
            snippet = item.get("snippet") or item.get("excerpt") or ""
            sources.append(
                EvidenceSource(
                    provider=self.name,
                    source_type=item.get("source_type", "web"),
                    title=title,
                    url=url,
                    snippet=snippet,
                    publisher=item.get("publisher"),
                    quality_score=float(item.get("score", 0.65)),
                )
            )
        return sources
