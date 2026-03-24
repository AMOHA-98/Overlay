from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from overlay.domain.enums import CheckabilityLabel
from overlay.domain.models import ClaimAnalysis, EvidenceSource, VerdictDecision
from overlay.storage.models import ClaimModel, ClaimSourceModel, SessionModel, SourceModel, TranscriptChunkModel, VerdictModel


class ClaimRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def save_analysis(
        self,
        claim: ClaimAnalysis,
        verdict: VerdictDecision | None,
        *,
        session_id: str | None = None,
        chunk_id: str | None = None,
    ) -> str:
        with self._session_factory() as session:
            status = "suppressed" if claim.checkability_label == CheckabilityLabel.NOT_CHECKABLE else "analyzed"
            if verdict is not None:
                status = "verified"
            record = ClaimModel(
                session_id=session_id,
                chunk_id=chunk_id,
                speaker=claim.speaker,
                raw_text=claim.raw_text,
                normalized_text=claim.normalized_text,
                claim_type=claim.claim_type.value,
                checkability_label=claim.checkability_label.value,
                checkability_score=claim.checkability_score,
                importance_label=claim.importance_label.value,
                importance_score=claim.importance_score,
                status=status,
                retrieval_strategy=verdict.retrieval_strategy if verdict else "not_run",
            )
            session.add(record)
            session.flush()

            if verdict is not None:
                session.add(
                    VerdictModel(
                        claim_id=record.id,
                        internal_verdict=verdict.internal_verdict.value,
                        public_verdict=verdict.public_verdict.value if verdict.public_verdict else None,
                        confidence=verdict.confidence,
                        reason_short=verdict.reason_short,
                        reason_long=verdict.reason_long,
                    )
                )
                self._attach_sources(session, record.id, verdict.sources)

            session.commit()
            return record.id

    def get_claim(self, claim_id: str) -> ClaimModel | None:
        with self._session_factory() as session:
            statement = (
                select(ClaimModel)
                .where(ClaimModel.id == claim_id)
                .options(
                    selectinload(ClaimModel.verdict),
                    selectinload(ClaimModel.source_links).selectinload(ClaimSourceModel.source),
                )
            )
            return session.scalar(statement)

    def list_claims_for_session(self, session_id: str) -> list[ClaimModel]:
        with self._session_factory() as session:
            statement = (
                select(ClaimModel)
                .where(ClaimModel.session_id == session_id)
                .options(
                    selectinload(ClaimModel.verdict),
                    selectinload(ClaimModel.source_links).selectinload(ClaimSourceModel.source),
                )
                .order_by(ClaimModel.created_at.desc())
            )
            return list(session.scalars(statement))

    @staticmethod
    def _attach_sources(session: Session, claim_id: str, sources: list[EvidenceSource]) -> None:
        for source in sources:
            source_record = SourceModel(
                provider=source.provider,
                source_type=source.source_type,
                title=source.title,
                url=source.url,
                snippet=source.snippet,
                publisher=source.publisher,
                published_at=source.published_at,
                retrieved_at=source.retrieved_at,
                quality_score=source.quality_score,
                stance=source.stance.value,
            )
            session.add(source_record)
            session.flush()
            session.add(ClaimSourceModel(claim_id=claim_id, source_id=source_record.id))


class SessionRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create_session(self, title: str | None = None, status: str = "active") -> str:
        with self._session_factory() as session:
            record = SessionModel(title=title, status=status)
            session.add(record)
            session.commit()
            return record.id

    def get_session(self, session_id: str) -> SessionModel | None:
        with self._session_factory() as session:
            return session.get(SessionModel, session_id)

    def create_chunk(
        self,
        *,
        session_id: str,
        text: str,
        speaker: str | None,
        start_ms: int | None,
        end_ms: int | None,
    ) -> str:
        with self._session_factory() as session:
            record = TranscriptChunkModel(
                session_id=session_id,
                text=text,
                speaker=speaker,
                start_ms=start_ms,
                end_ms=end_ms,
            )
            session.add(record)
            session.commit()
            return record.id
