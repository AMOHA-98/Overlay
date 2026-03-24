from fastapi import FastAPI

from overlay.api.routes.claims import router as claims_router
from overlay.api.routes.health import router as health_router
from overlay.api.routes.sessions import router as sessions_router
from overlay.core.config import Settings, get_settings
from overlay.core.database import Base, build_session_factory
from overlay.providers.errors import ProviderError
from overlay.providers.llm.heuristic import HeuristicLLMClient
from overlay.providers.llm.openai_responses import OpenAIResponsesLLMClient
from overlay.providers.retrieval.mock import MockRetrievalProvider
from overlay.providers.retrieval.openai_web_search import OpenAIWebSearchProvider
from overlay.providers.retrieval.parallel_search import ParallelSearchProvider
from overlay.providers.transcription.mock import MockTranscriptionProvider
from overlay.providers.transcription.openai_audio import OpenAIAudioTranscriptionProvider
from overlay.services.analysis import AnalysisService
from overlay.services.events import SessionEventBus
from overlay.services.sessions import SessionService
from overlay.services.transcription import TranscriptionService
from overlay.services.verification import RetrievalRegistry, VerificationService
from overlay.storage.repository import ClaimRepository, SessionRepository


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    session_factory = build_session_factory(resolved_settings)
    Base.metadata.create_all(bind=session_factory.kw["bind"])

    llm_client = _build_llm_client(resolved_settings)
    retrieval_registry = _build_retrieval_registry(resolved_settings)
    transcription_service = TranscriptionService(_build_transcription_provider(resolved_settings))
    claim_repository = ClaimRepository(session_factory)
    session_repository = SessionRepository(session_factory)
    verification_service = VerificationService(retrieval_registry)
    analysis_service = AnalysisService(llm_client, verification_service, claim_repository)
    event_bus = SessionEventBus()
    session_service = SessionService(
        session_repository=session_repository,
        claim_repository=claim_repository,
        analysis_service=analysis_service,
        event_bus=event_bus,
        transcription_service=transcription_service,
    )

    app = FastAPI(title=resolved_settings.app_name)
    app.state.settings = resolved_settings
    app.state.session_factory = session_factory
    app.state.claim_repository = claim_repository
    app.state.session_repository = session_repository
    app.state.analysis_service = analysis_service
    app.state.session_service = session_service
    app.include_router(health_router)
    app.include_router(claims_router)
    app.include_router(sessions_router)
    return app


def _build_llm_client(settings: Settings):
    if settings.llm_provider == "openai":
        try:
            return OpenAIResponsesLLMClient(settings)
        except ProviderError:
            return HeuristicLLMClient()
    return HeuristicLLMClient()


def _build_retrieval_registry(settings: Settings) -> RetrievalRegistry:
    providers = {
        "mock": MockRetrievalProvider(),
        "openai_web_search": OpenAIWebSearchProvider(settings),
        "parallel_search": ParallelSearchProvider(settings),
    }
    default_provider = settings.retrieval_provider if settings.retrieval_provider in providers else "mock"
    return RetrievalRegistry(providers=providers, default_provider=default_provider)


def _build_transcription_provider(settings: Settings):
    if settings.transcription_provider == "openai_audio":
        try:
            provider = OpenAIAudioTranscriptionProvider(settings)
            if provider.is_available():
                return provider
        except ProviderError:
            pass
    return MockTranscriptionProvider()


app = create_app()
