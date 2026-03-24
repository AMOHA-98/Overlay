import json

import httpx

from overlay.core.config import Settings
from overlay.domain.enums import EvidenceStance
from overlay.domain.models import ClaimAnalysis, EvidenceSource, RetrievalPlan
from overlay.providers.errors import ProviderError


class OpenAIWebSearchProvider:
    name = "openai_web_search"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        return bool(self._settings.openai_api_key)

    def search(self, plan: RetrievalPlan, claim: ClaimAnalysis) -> list[EvidenceSource]:
        if not self.is_available():
            raise ProviderError("OPENAI_API_KEY is required for OpenAI web search.")
        prompt = (
            "Find current web sources to help verify the following claim. "
            "Return strict JSON with a top-level `sources` array. Each item must contain: "
            "title, url, snippet, source_type, publisher, quality_score, stance. "
            "Use stance values from: supports, contradicts, mixed, context, unknown.\n"
            f"claim={claim.model_dump_json()}\nqueries={plan.queries!r}"
        )
        headers = {
            "Authorization": f"Bearer {self._settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._settings.openai_model,
            "input": prompt,
            "tools": [{"type": "web_search"}],
        }
        with httpx.Client(timeout=self._settings.request_timeout_seconds) as client:
            response = client.post("https://api.openai.com/v1/responses", headers=headers, json=body)
        response.raise_for_status()
        payload = response.json()
        output_text = payload.get("output_text")
        if not output_text:
            raise ProviderError("OpenAI web search did not return output_text.")
        try:
            parsed = json.loads(output_text)
        except json.JSONDecodeError as exc:
            raise ProviderError("OpenAI web search returned invalid JSON.") from exc
        raw_sources = parsed.get("sources")
        if raw_sources is None:
            raise ProviderError("OpenAI web search returned invalid JSON.")
        return [
            EvidenceSource(
                provider=self.name,
                source_type=item["source_type"],
                title=item["title"],
                url=item["url"],
                snippet=item["snippet"],
                publisher=item.get("publisher"),
                quality_score=float(item.get("quality_score", 0.6)),
                stance=EvidenceStance(item.get("stance", "unknown")),
            )
            for item in raw_sources
        ]
