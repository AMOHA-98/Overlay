import json

import httpx

from overlay.core.config import Settings
from overlay.domain.models import ClaimAnalysis, RetrievalPlan, VerdictDecision
from overlay.providers.errors import ProviderError


class OpenAIResponsesLLMClient:
    name = "openai"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if not settings.openai_api_key:
            raise ProviderError("OPENAI_API_KEY is required for the OpenAI LLM client.")

    def extract_claims(self, text: str, speaker: str | None = None) -> list[ClaimAnalysis]:
        prompt = (
            "Extract atomic factual claims from the transcript text. "
            "Return strict JSON with a top-level `claims` array. Each item must contain: "
            "raw_text, normalized_text, claim_type, checkability_label, checkability_score, "
            "importance_label, importance_score. Use the speaker field if provided.\n"
            f"speaker={speaker!r}\ntext={text!r}"
        )
        payload = self._request_json(prompt)
        return [ClaimAnalysis.model_validate({**item, "speaker": speaker}) for item in payload["claims"]]

    def plan_retrieval(self, claim: ClaimAnalysis) -> RetrievalPlan:
        prompt = (
            "Create a web retrieval plan for this claim. Return strict JSON with keys: "
            "`queries` (array of strings), `strategy`, and optional `rationale`.\n"
            f"claim={claim.model_dump_json()}"
        )
        return RetrievalPlan.model_validate(self._request_json(prompt))

    def explain_verdict(self, claim: ClaimAnalysis, verdict: VerdictDecision) -> VerdictDecision:
        prompt = (
            "Rewrite the verdict explanation in a neutral fact-checking tone. "
            "Return strict JSON with keys `reason_short` and `reason_long`.\n"
            f"claim={claim.model_dump_json()}\nverdict={verdict.model_dump_json()}"
        )
        payload = self._request_json(prompt)
        verdict.reason_short = payload["reason_short"]
        verdict.reason_long = payload.get("reason_long")
        return verdict

    def _request_json(self, prompt: str) -> dict:
        headers = {
            "Authorization": f"Bearer {self._settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._settings.openai_model,
            "input": prompt,
        }
        with httpx.Client(timeout=self._settings.request_timeout_seconds) as client:
            response = client.post("https://api.openai.com/v1/responses", headers=headers, json=body)
        response.raise_for_status()
        data = response.json()
        output_text = data.get("output_text")
        if not output_text:
            raise ProviderError("OpenAI Responses API did not return output_text.")
        try:
            return json.loads(output_text)
        except json.JSONDecodeError as exc:
            raise ProviderError("OpenAI Responses API returned non-JSON output.") from exc
