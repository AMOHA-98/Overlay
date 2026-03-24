from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: str | None = None
    status: str = "active"


class CreateSessionResponse(BaseModel):
    session_id: str
    status: str


class IngestChunkRequest(BaseModel):
    text: str = Field(min_length=1)
    speaker: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    verify: bool = True
    retrieval_provider: str | None = None


class IngestChunkResponse(BaseModel):
    session_id: str
    chunk_id: str
    status: str


class IngestAudioChunkRequest(BaseModel):
    audio_base64: str = Field(min_length=1)
    mime_type: str = "audio/wav"
    speaker: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    verify: bool = True
    retrieval_provider: str | None = None
    filename: str = "audio.wav"


class IngestAudioChunkResponse(BaseModel):
    session_id: str
    chunk_id: str
    transcript_text: str
    status: str


class FeedSourceResponse(BaseModel):
    provider: str
    title: str
    url: str
    source_type: str


class FeedItemResponse(BaseModel):
    claim_id: str
    speaker: str | None = None
    quote: str
    claim: str
    verdict: str | None = None
    internal_verdict: str | None = None
    confidence: float | None = None
    reason_short: str | None = None
    sources: list[FeedSourceResponse]
    occurrence_count: int
    created_at: str


class SessionFeedResponse(BaseModel):
    session_id: str
    items: list[FeedItemResponse]
    count: int


class SessionEventResponse(BaseModel):
    cursor: int
    event_type: str
    session_id: str
    payload: dict
    created_at: str


class SessionEventsResponse(BaseModel):
    session_id: str
    events: list[SessionEventResponse]
    next_cursor: int
