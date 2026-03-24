import base64
import hashlib
from dataclasses import dataclass

from overlay.services.analysis import AnalysisResult, AnalysisService
from overlay.services.events import SessionEventBus
from overlay.services.transcription import TranscriptionService
from overlay.storage.repository import ClaimRepository, SessionRepository


@dataclass
class SessionService:
    session_repository: SessionRepository
    claim_repository: ClaimRepository
    analysis_service: AnalysisService
    event_bus: SessionEventBus
    transcription_service: TranscriptionService

    def create_session(self, title: str | None = None, status: str = "active") -> str:
        session_id = self.session_repository.create_session(title=title, status=status)
        self.event_bus.publish(session_id, "session.created", {"status": status, "title": title})
        return session_id

    def ingest_chunk(
        self,
        *,
        session_id: str,
        text: str,
        speaker: str | None,
        start_ms: int | None,
        end_ms: int | None,
        verify: bool,
        retrieval_provider: str | None,
    ) -> str:
        chunk_id = self.session_repository.create_chunk(
            session_id=session_id,
            text=text,
            speaker=speaker,
            start_ms=start_ms,
            end_ms=end_ms,
        )
        self.event_bus.publish(
            session_id,
            "chunk.accepted",
            {"chunk_id": chunk_id, "speaker": speaker, "start_ms": start_ms, "end_ms": end_ms},
        )
        return chunk_id

    def process_chunk(
        self,
        *,
        session_id: str,
        chunk_id: str,
        text: str,
        speaker: str | None,
        verify: bool,
        retrieval_provider: str | None,
    ) -> list[AnalysisResult]:
        results = self.analysis_service.analyze(
            text=text,
            speaker=speaker,
            verify=verify,
            retrieval_provider=retrieval_provider,
            session_id=session_id,
            chunk_id=chunk_id,
        )
        self.event_bus.publish(
            session_id,
            "chunk.processed",
            {"chunk_id": chunk_id, "claim_ids": [result.claim_id for result in results]},
        )
        return results

    def ingest_audio_chunk(
        self,
        *,
        session_id: str,
        audio_base64: str,
        mime_type: str,
        speaker: str | None,
        start_ms: int | None,
        end_ms: int | None,
        verify: bool,
        retrieval_provider: str | None,
        filename: str = "audio.wav",
    ) -> tuple[str, str]:
        audio_bytes = base64.b64decode(audio_base64.encode("utf-8"))
        transcript = self.transcription_service.transcribe(audio_bytes, mime_type, filename)
        self.event_bus.publish(
            session_id,
            "audio.transcribed",
            {"provider": transcript.provider, "text": transcript.text, "latency_hint": transcript.latency_hint},
        )
        chunk_id = self.ingest_chunk(
            session_id=session_id,
            text=transcript.text,
            speaker=speaker,
            start_ms=start_ms,
            end_ms=end_ms,
            verify=verify,
            retrieval_provider=retrieval_provider,
        )
        return chunk_id, transcript.text

    def get_feed(self, session_id: str, dedupe: bool = True) -> list[dict]:
        claims = self.claim_repository.list_claims_for_session(session_id)
        if not dedupe:
            return [self._claim_to_feed_item(record, 1) for record in claims]

        grouped: dict[str, list] = {}
        for record in claims:
            key = self._dedupe_key(record.speaker, record.normalized_text)
            grouped.setdefault(key, []).append(record)

        items: list[dict] = []
        for records in grouped.values():
            records.sort(key=lambda record: record.created_at, reverse=True)
            representative = records[0]
            items.append(self._claim_to_feed_item(representative, len(records)))
        items.sort(key=lambda item: item["created_at"], reverse=True)
        return items

    @staticmethod
    def _dedupe_key(speaker: str | None, normalized_text: str) -> str:
        digest = hashlib.sha1(f"{speaker or ''}:{normalized_text.strip().lower()}".encode("utf-8")).hexdigest()
        return digest

    @staticmethod
    def _claim_to_feed_item(record, occurrence_count: int) -> dict:
        sources = [
            {
                "provider": link.source.provider,
                "title": link.source.title,
                "url": link.source.url,
                "source_type": link.source.source_type,
            }
            for link in record.source_links
        ]
        return {
            "claim_id": record.id,
            "speaker": record.speaker,
            "quote": record.raw_text,
            "claim": record.normalized_text,
            "verdict": record.verdict.public_verdict if record.verdict else None,
            "internal_verdict": record.verdict.internal_verdict if record.verdict else None,
            "confidence": record.verdict.confidence if record.verdict else None,
            "reason_short": record.verdict.reason_short if record.verdict else None,
            "sources": sources[:3],
            "occurrence_count": occurrence_count,
            "created_at": record.created_at.isoformat(),
        }
