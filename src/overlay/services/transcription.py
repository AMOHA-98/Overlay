from overlay.domain.models import TranscriptionResult
from overlay.providers.transcription.base import TranscriptionProvider


class TranscriptionService:
    def __init__(self, provider: TranscriptionProvider) -> None:
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return self._provider.name

    def transcribe(self, audio_bytes: bytes, mime_type: str, filename: str = "audio.wav") -> TranscriptionResult:
        return self._provider.transcribe(audio_bytes, mime_type, filename)
