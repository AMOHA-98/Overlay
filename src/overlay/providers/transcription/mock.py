from overlay.domain.models import TranscriptionResult


class MockTranscriptionProvider:
    name = "mock"

    def is_available(self) -> bool:
        return True

    def transcribe(self, audio_bytes: bytes, mime_type: str, filename: str = "audio.wav") -> TranscriptionResult:
        try:
            text = audio_bytes.decode("utf-8").strip()
        except UnicodeDecodeError:
            text = ""
        return TranscriptionResult(text=text, provider=self.name, latency_hint="near_real_time")
