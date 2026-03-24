import httpx

from overlay.core.config import Settings
from overlay.domain.models import TranscriptionResult
from overlay.providers.errors import ProviderError


class OpenAIAudioTranscriptionProvider:
    name = "openai_audio"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_available(self) -> bool:
        return bool(self._settings.openai_api_key)

    def transcribe(self, audio_bytes: bytes, mime_type: str, filename: str = "audio.wav") -> TranscriptionResult:
        if not self.is_available():
            raise ProviderError("OPENAI_API_KEY is required for audio transcription.")
        headers = {"Authorization": f"Bearer {self._settings.openai_api_key}"}
        data = {
            "model": self._settings.transcription_model,
            "language": "en",
        }
        files = {"file": (filename, audio_bytes, mime_type)}
        with httpx.Client(timeout=self._settings.request_timeout_seconds) as client:
            response = client.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers=headers,
                data=data,
                files=files,
            )
        response.raise_for_status()
        payload = response.json()
        text = payload.get("text")
        if not text:
            raise ProviderError("OpenAI transcription did not return text.")
        return TranscriptionResult(text=text, provider=self.name, latency_hint="near_real_time")
