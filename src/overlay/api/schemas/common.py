from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    llm_provider: str
    retrieval_provider: str
    transcription_provider: str
