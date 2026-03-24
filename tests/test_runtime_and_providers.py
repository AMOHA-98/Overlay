import json
from types import SimpleNamespace

import httpx
import pytest

from overlay.api import app as app_module
from overlay.api.dependencies import get_session
from overlay.cli import main
from overlay.core.config import Settings
from overlay.core.database import get_db_session
from overlay.domain.enums import (
    CheckabilityLabel,
    ClaimType,
    EvidenceStance,
    ImportanceLabel,
    InternalVerdict,
)
from overlay.domain.models import ClaimAnalysis, RetrievalPlan, VerdictDecision
from overlay.providers.errors import ProviderError
from overlay.providers.llm.heuristic import HeuristicLLMClient
from overlay.providers.llm.openai_responses import OpenAIResponsesLLMClient
from overlay.providers.retrieval.mock import MockRetrievalProvider
from overlay.providers.retrieval.openai_web_search import OpenAIWebSearchProvider
from overlay.providers.retrieval.parallel_search import ParallelSearchProvider
from overlay.services.verification import RetrievalRegistry, VerificationService


class DummySession:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                "boom",
                request=httpx.Request("POST", "https://example.com"),
                response=httpx.Response(self.status_code),
            )

    def json(self) -> dict:
        return self._payload


class FakeClient:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code
        self.last_url = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, url: str, headers=None, json=None):
        self.last_url = url
        return FakeResponse(self.payload, self.status_code)


def build_claim(checkability: CheckabilityLabel = CheckabilityLabel.CHECKABLE) -> ClaimAnalysis:
    return ClaimAnalysis(
        raw_text="We created 2 million jobs last year",
        normalized_text="The speaker's side created 2 million jobs last year",
        claim_type=ClaimType.NUMERIC_STATISTICAL,
        checkability_label=checkability,
        checkability_score=0.93,
        importance_label=ImportanceLabel.MAJOR,
        importance_score=0.86,
    )


def test_cli_main_invokes_uvicorn(monkeypatch):
    called = {}

    monkeypatch.setattr("overlay.cli.create_app", lambda: "app")

    def fake_run(app, host, port):
        called["app"] = app
        called["host"] = host
        called["port"] = port

    monkeypatch.setattr("uvicorn.run", fake_run)

    main()

    assert called == {"app": "app", "host": "0.0.0.0", "port": 8000}


def test_get_db_session_closes_session():
    session = DummySession()
    generator = get_db_session(lambda: session)

    yielded = next(generator)

    assert yielded is session
    with pytest.raises(StopIteration):
        next(generator)
    assert session.closed is True


def test_dependency_get_session_delegates_to_factory():
    session = DummySession()
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(session_factory=lambda: session)))
    generator = get_session(request)

    assert next(generator) is session
    with pytest.raises(StopIteration):
        next(generator)
    assert session.closed is True


def test_build_llm_client_falls_back_to_heuristic_when_openai_unavailable():
    settings = Settings(llm_provider="openai")

    client = app_module._build_llm_client(settings)

    assert isinstance(client, HeuristicLLMClient)


def test_build_transcription_provider_selects_openai_when_available():
    provider = app_module._build_transcription_provider(
        Settings(transcription_provider="openai_audio", OPENAI_API_KEY="test-key")
    )

    assert provider.name == "openai_audio"


def test_build_transcription_provider_falls_back_to_mock():
    provider = app_module._build_transcription_provider(Settings(transcription_provider="openai_audio"))

    assert provider.name == "mock"


def test_heuristic_client_handles_contextless_explanation_and_claim_types():
    client = HeuristicLLMClient()
    claims = client.extract_claims("This bill passed in March because our policy worked.")

    assert {claim.claim_type for claim in claims} >= {ClaimType.LEGAL_PROCEDURAL}
    verdict = VerdictDecision(
        internal_verdict=InternalVerdict.INSUFFICIENT_EVIDENCE,
        confidence=0.2,
        reason_short="Not enough evidence.",
    )
    explained = client.explain_verdict(claims[0], verdict)
    assert explained.reason_long == "No sources were available for verification."


def test_heuristic_client_handles_source_backed_explanations_and_additional_types():
    client = HeuristicLLMClient()
    policy_claim = client.extract_claims("The administration record changed.")[0]
    causal_claim = client.extract_claims("The tax cuts caused inflation.")[0]
    generic_claim = client.extract_claims("The sky is blue.")[0]
    partly_checkable_claim = client.extract_claims("Crime increased.")[0]

    explained = client.explain_verdict(
        policy_claim,
        VerdictDecision(
            internal_verdict=InternalVerdict.SUPPORTED,
            confidence=0.8,
            reason_short="Supported.",
            sources=[
                MockRetrievalProvider().search(
                    RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"),
                    build_claim(),
                )[0]
            ],
        ),
    )

    assert policy_claim.claim_type == ClaimType.POLICY_RECORD
    assert causal_claim.claim_type == ClaimType.CAUSAL_CLAIM
    assert generic_claim.claim_type == ClaimType.GENERAL_FACTUAL
    assert partly_checkable_claim.checkability_label == CheckabilityLabel.PARTLY_CHECKABLE
    assert "Claim checked against 1 source(s)" in explained.reason_long


def test_heuristic_planner_handles_numeric_and_legal_queries():
    client = HeuristicLLMClient()
    numeric_plan = client.plan_retrieval(build_claim())
    legal_claim = client.extract_claims("The bill passed in March.")[0]
    legal_plan = client.plan_retrieval(legal_claim)

    assert "official statistics" in numeric_plan.queries[-1]
    assert "official record" in legal_plan.queries[-1]


def test_heuristic_private_helpers_cover_atomic_split_and_causal_detection():
    client = HeuristicLLMClient()

    assert client._split_atomic_claims("A and ") == ["A"]
    assert client._detect_claim_type("caused inflation") == ClaimType.CAUSAL_CLAIM
    assert client._detect_claim_type("plain statement") == ClaimType.GENERAL_FACTUAL


def test_mock_retrieval_provider_handles_context_and_empty_results():
    provider = MockRetrievalProvider()

    context_sources = provider.search(
        RetrievalPlan(queries=["crime is up"], strategy="single_pass_web_search"),
        ClaimAnalysis(
            raw_text="Crime is up",
            normalized_text="Crime is up",
            claim_type=ClaimType.GENERAL_FACTUAL,
            checkability_label=CheckabilityLabel.PARTLY_CHECKABLE,
            checkability_score=0.58,
            importance_label=ImportanceLabel.MAJOR,
            importance_score=0.86,
        ),
    )
    empty_sources = provider.search(
        RetrievalPlan(queries=["obscure claim"], strategy="single_pass_web_search"),
        ClaimAnalysis(
            raw_text="Obscure claim",
            normalized_text="Obscure claim",
            claim_type=ClaimType.GENERAL_FACTUAL,
            checkability_label=CheckabilityLabel.CHECKABLE,
            checkability_score=0.7,
            importance_label=ImportanceLabel.MINOR,
            importance_score=0.3,
        ),
    )
    bill_sources = provider.search(
        RetrievalPlan(queries=["bill passed in march"], strategy="single_pass_web_search"),
        ClaimAnalysis(
            raw_text="The bill passed in March",
            normalized_text="The bill passed in March",
            claim_type=ClaimType.LEGAL_PROCEDURAL,
            checkability_label=CheckabilityLabel.CHECKABLE,
            checkability_score=0.8,
            importance_label=ImportanceLabel.MAJOR,
            importance_score=0.86,
        ),
    )

    assert provider.is_available() is True
    assert context_sources[0].stance == EvidenceStance.CONTEXT
    assert bill_sources[0].title == "Parliamentary votes record"
    assert empty_sources == []


def test_openai_llm_client_parses_json(monkeypatch):
    payload = {"output_text": json.dumps({"claims": [build_claim().model_dump(mode="json")]})}
    monkeypatch.setattr(
        "overlay.providers.llm.openai_responses.httpx.Client",
        lambda timeout: FakeClient(payload),
    )
    client = OpenAIResponsesLLMClient(Settings(OPENAI_API_KEY="test-key"))

    claims = client.extract_claims("We created 2 million jobs last year")

    assert claims[0].claim_type == ClaimType.NUMERIC_STATISTICAL


def test_openai_llm_client_raises_on_invalid_json(monkeypatch):
    monkeypatch.setattr(
        "overlay.providers.llm.openai_responses.httpx.Client",
        lambda timeout: FakeClient({"output_text": "not-json"}),
    )
    client = OpenAIResponsesLLMClient(Settings(OPENAI_API_KEY="test-key"))

    with pytest.raises(ProviderError):
        client.plan_retrieval(build_claim())


def test_openai_llm_client_explains_verdict_and_handles_missing_output(monkeypatch):
    payload = {"output_text": json.dumps({"reason_short": "Rewritten", "reason_long": "Expanded"})}
    monkeypatch.setattr(
        "overlay.providers.llm.openai_responses.httpx.Client",
        lambda timeout: FakeClient(payload),
    )
    client = OpenAIResponsesLLMClient(Settings(OPENAI_API_KEY="test-key"))

    verdict = client.explain_verdict(
        build_claim(),
        VerdictDecision(
            internal_verdict=InternalVerdict.SUPPORTED,
            confidence=0.9,
            reason_short="Original",
        ),
    )

    assert verdict.reason_short == "Rewritten"
    monkeypatch.setattr(
        "overlay.providers.llm.openai_responses.httpx.Client",
        lambda timeout: FakeClient({}),
    )
    with pytest.raises(ProviderError):
        client.extract_claims("We created jobs")


def test_openai_web_search_provider_parses_sources(monkeypatch):
    payload = {
        "output_text": json.dumps(
            {
                "sources": [
                    {
                        "title": "Source",
                        "url": "https://example.com/source",
                        "snippet": "Snippet",
                        "source_type": "official_stat",
                        "publisher": "Office",
                        "quality_score": 0.9,
                        "stance": "supports",
                    }
                ]
            }
        )
    }
    monkeypatch.setattr(
        "overlay.providers.retrieval.openai_web_search.httpx.Client",
        lambda timeout: FakeClient(payload),
    )
    provider = OpenAIWebSearchProvider(Settings(OPENAI_API_KEY="test-key"))

    sources = provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    assert provider.is_available() is True
    assert sources[0].stance == EvidenceStance.SUPPORTS


def test_openai_web_search_provider_handles_unavailable_and_invalid_json(monkeypatch):
    provider = OpenAIWebSearchProvider(Settings())

    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    monkeypatch.setattr(
        "overlay.providers.retrieval.openai_web_search.httpx.Client",
        lambda timeout: FakeClient({"output_text": "nope"}),
    )
    provider = OpenAIWebSearchProvider(Settings(OPENAI_API_KEY="test-key"))
    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    monkeypatch.setattr(
        "overlay.providers.retrieval.openai_web_search.httpx.Client",
        lambda timeout: FakeClient({"output_text": json.dumps({"unexpected": []})}),
    )
    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    monkeypatch.setattr(
        "overlay.providers.retrieval.openai_web_search.httpx.Client",
        lambda timeout: FakeClient({}),
    )
    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())


def test_parallel_search_provider_parses_results(monkeypatch):
    payload = {
        "results": [
            {
                "title": "Result",
                "url": "https://example.com/result",
                "snippet": "Snippet",
                "publisher": "Publisher",
                "score": 0.7,
            }
        ]
    }
    monkeypatch.setattr(
        "overlay.providers.retrieval.parallel_search.httpx.Client",
        lambda timeout: FakeClient(payload),
    )
    provider = ParallelSearchProvider(Settings(PARALLEL_API_KEY="parallel-key"))

    sources = provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    assert provider.is_available() is True
    assert sources[0].title == "Result"


def test_parallel_search_provider_handles_invalid_and_unavailable(monkeypatch):
    provider = ParallelSearchProvider(Settings())

    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    monkeypatch.setattr(
        "overlay.providers.retrieval.parallel_search.httpx.Client",
        lambda timeout: FakeClient({"results": "bad-shape"}),
    )
    provider = ParallelSearchProvider(Settings(PARALLEL_API_KEY="parallel-key"))
    with pytest.raises(ProviderError):
        provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim())

    monkeypatch.setattr(
        "overlay.providers.retrieval.parallel_search.httpx.Client",
        lambda timeout: FakeClient({"results": [{"title": "Missing URL"}]}),
    )
    assert provider.search(RetrievalPlan(queries=["jobs"], strategy="single_pass_web_search"), build_claim()) == []


def test_verification_returns_not_checkable_for_rhetorical_claim():
    registry = RetrievalRegistry(providers={"mock": MockRetrievalProvider()}, default_provider="mock")
    service = VerificationService(registry)

    verdict = service.verify(
        build_claim(CheckabilityLabel.NOT_CHECKABLE),
        RetrievalPlan(queries=["rhetoric"], strategy="single_pass_web_search"),
    )

    assert verdict.internal_verdict == InternalVerdict.NOT_CHECKABLE
