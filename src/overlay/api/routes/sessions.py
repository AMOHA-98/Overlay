from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from overlay.api.dependencies import get_session_repository, get_session_service
from overlay.api.schemas.sessions import (
    CreateSessionRequest,
    CreateSessionResponse,
    FeedItemResponse,
    FeedSourceResponse,
    IngestAudioChunkRequest,
    IngestAudioChunkResponse,
    IngestChunkRequest,
    IngestChunkResponse,
    SessionEventResponse,
    SessionEventsResponse,
    SessionFeedResponse,
)
from overlay.services.sessions import SessionService
from overlay.storage.repository import SessionRepository

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=CreateSessionResponse)
def create_session(
    payload: CreateSessionRequest,
    session_service: SessionService = Depends(get_session_service),
) -> CreateSessionResponse:
    session_id = session_service.create_session(title=payload.title, status=payload.status)
    return CreateSessionResponse(session_id=session_id, status=payload.status)


@router.post("/{session_id}/chunks", response_model=IngestChunkResponse)
def ingest_chunk(
    session_id: str,
    payload: IngestChunkRequest,
    background_tasks: BackgroundTasks,
    session_repository: SessionRepository = Depends(get_session_repository),
    session_service: SessionService = Depends(get_session_service),
) -> IngestChunkResponse:
    _ensure_session_exists(session_id, session_repository)
    chunk_id = session_service.ingest_chunk(
        session_id=session_id,
        text=payload.text,
        speaker=payload.speaker,
        start_ms=payload.start_ms,
        end_ms=payload.end_ms,
        verify=payload.verify,
        retrieval_provider=payload.retrieval_provider,
    )
    background_tasks.add_task(
        session_service.process_chunk,
        session_id=session_id,
        chunk_id=chunk_id,
        text=payload.text,
        speaker=payload.speaker,
        verify=payload.verify,
        retrieval_provider=payload.retrieval_provider,
    )
    return IngestChunkResponse(session_id=session_id, chunk_id=chunk_id, status="accepted")


@router.post("/{session_id}/audio-chunks", response_model=IngestAudioChunkResponse)
def ingest_audio_chunk(
    session_id: str,
    payload: IngestAudioChunkRequest,
    background_tasks: BackgroundTasks,
    session_repository: SessionRepository = Depends(get_session_repository),
    session_service: SessionService = Depends(get_session_service),
) -> IngestAudioChunkResponse:
    _ensure_session_exists(session_id, session_repository)
    chunk_id, transcript_text = session_service.ingest_audio_chunk(
        session_id=session_id,
        audio_base64=payload.audio_base64,
        mime_type=payload.mime_type,
        speaker=payload.speaker,
        start_ms=payload.start_ms,
        end_ms=payload.end_ms,
        verify=payload.verify,
        retrieval_provider=payload.retrieval_provider,
        filename=payload.filename,
    )
    background_tasks.add_task(
        session_service.process_chunk,
        session_id=session_id,
        chunk_id=chunk_id,
        text=transcript_text,
        speaker=payload.speaker,
        verify=payload.verify,
        retrieval_provider=payload.retrieval_provider,
    )
    return IngestAudioChunkResponse(
        session_id=session_id,
        chunk_id=chunk_id,
        transcript_text=transcript_text,
        status="accepted",
    )


@router.get("/{session_id}/feed", response_model=SessionFeedResponse)
def get_feed(
    session_id: str,
    dedupe: bool = Query(default=True),
    session_repository: SessionRepository = Depends(get_session_repository),
    session_service: SessionService = Depends(get_session_service),
) -> SessionFeedResponse:
    _ensure_session_exists(session_id, session_repository)
    items = [
        FeedItemResponse(
            **{
                **item,
                "sources": [FeedSourceResponse(**source) for source in item["sources"]],
            }
        )
        for item in session_service.get_feed(session_id, dedupe=dedupe)
    ]
    return SessionFeedResponse(session_id=session_id, items=items, count=len(items))


@router.get("/{session_id}/events", response_model=SessionEventsResponse)
def get_events(
    session_id: str,
    after: int = Query(default=0, ge=0),
    session_repository: SessionRepository = Depends(get_session_repository),
    session_service: SessionService = Depends(get_session_service),
) -> SessionEventsResponse:
    _ensure_session_exists(session_id, session_repository)
    events, next_cursor = session_service.event_bus.list_events(session_id, after)
    return SessionEventsResponse(
        session_id=session_id,
        next_cursor=next_cursor,
        events=[
            SessionEventResponse(
                cursor=event.cursor,
                event_type=event.event_type,
                session_id=event.session_id,
                payload=event.payload,
                created_at=event.created_at.isoformat(),
            )
            for event in events
        ],
    )


def _ensure_session_exists(session_id: str, session_repository: SessionRepository) -> None:
    if session_repository.get_session(session_id) is None:
        raise HTTPException(status_code=404, detail="Session not found.")
