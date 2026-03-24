import httpx
import pytest

from overlay.core.config import Settings
from overlay.domain.models import TranscriptionResult
from overlay.providers.errors import ProviderError
from overlay.providers.transcription.mock import MockTranscriptionProvider
from overlay.providers.transcription.openai_audio import OpenAIAudioTranscriptionProvider
from overlay.services.transcription import TranscriptionService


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

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, url: str, headers=None, data=None, files=None):
        return FakeResponse(self.payload, self.status_code)


def test_mock_transcription_provider_decodes_utf8_audio():
    provider = MockTranscriptionProvider()

    result = provider.transcribe(b"We created 2 million jobs", "audio/wav")

    assert provider.is_available() is True
    assert result.text == "We created 2 million jobs"


def test_openai_audio_provider_handles_success_and_missing_text(monkeypatch):
    monkeypatch.setattr(
        "overlay.providers.transcription.openai_audio.httpx.Client",
        lambda timeout: FakeClient({"text": "Inflation fell"}),
    )
    provider = OpenAIAudioTranscriptionProvider(Settings(OPENAI_API_KEY="test-key"))

    result = provider.transcribe(b"audio", "audio/wav")

    assert provider.is_available() is True
    assert result.text == "Inflation fell"

    monkeypatch.setattr(
        "overlay.providers.transcription.openai_audio.httpx.Client",
        lambda timeout: FakeClient({}),
    )
    with pytest.raises(ProviderError):
        provider.transcribe(b"audio", "audio/wav")


def test_openai_audio_provider_requires_api_key():
    provider = OpenAIAudioTranscriptionProvider(Settings())

    with pytest.raises(ProviderError):
        provider.transcribe(b"audio", "audio/wav")


def test_mock_transcription_provider_handles_binary_input_and_service_property():
    provider = MockTranscriptionProvider()
    service = TranscriptionService(provider)

    result = service.transcribe(b"\xff\xfe", "audio/wav")

    assert service.provider_name == "mock"
    assert isinstance(result, TranscriptionResult)
    assert result.text == ""
