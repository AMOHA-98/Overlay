from typing import Protocol

from overlay.domain.models import TranscriptionResult


class TranscriptionProvider(Protocol):
    name: str

    def is_available(self) -> bool:
        ...

    def transcribe(self, audio_bytes: bytes, mime_type: str, filename: str = "audio.wav") -> TranscriptionResult:
        ...
