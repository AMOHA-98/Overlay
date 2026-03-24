from fastapi import APIRouter, Request

from overlay.api.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def healthcheck(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        llm_provider=request.app.state.settings.llm_provider,
        retrieval_provider=request.app.state.settings.retrieval_provider,
        transcription_provider=request.app.state.settings.transcription_provider,
    )
