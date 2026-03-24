from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from overlay.core.database import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


def prefixed_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class SessionModel(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("sess"))
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TranscriptChunkModel(Base):
    __tablename__ = "transcript_chunks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("chunk"))
    session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id"), nullable=True)
    speaker: Mapped[str | None] = mapped_column(String(255), nullable=True)
    text: Mapped[str] = mapped_column(Text())
    start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ClaimModel(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("claim"))
    session_id: Mapped[str | None] = mapped_column(ForeignKey("sessions.id"), nullable=True)
    chunk_id: Mapped[str | None] = mapped_column(ForeignKey("transcript_chunks.id"), nullable=True)
    speaker: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text())
    normalized_text: Mapped[str] = mapped_column(Text())
    claim_type: Mapped[str] = mapped_column(String(64))
    checkability_label: Mapped[str] = mapped_column(String(32))
    checkability_score: Mapped[float] = mapped_column(Float())
    importance_label: Mapped[str] = mapped_column(String(16))
    importance_score: Mapped[float] = mapped_column(Float())
    status: Mapped[str] = mapped_column(String(32))
    retrieval_strategy: Mapped[str] = mapped_column(String(64), default="not_run")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    verdict: Mapped["VerdictModel | None"] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
        uselist=False,
    )
    source_links: Mapped[list["ClaimSourceModel"]] = relationship(
        back_populates="claim",
        cascade="all, delete-orphan",
    )


class VerdictModel(Base):
    __tablename__ = "verdicts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("verdict"))
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), unique=True)
    internal_verdict: Mapped[str] = mapped_column(String(64))
    public_verdict: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[float] = mapped_column(Float())
    reason_short: Mapped[str] = mapped_column(Text())
    reason_long: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    claim: Mapped[ClaimModel] = relationship(back_populates="verdict")


class SourceModel(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("src"))
    provider: Mapped[str] = mapped_column(String(64))
    source_type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(512))
    url: Mapped[str] = mapped_column(String(2048))
    snippet: Mapped[str] = mapped_column(Text())
    publisher: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    quality_score: Mapped[float] = mapped_column(Float())
    stance: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    claim_links: Mapped[list["ClaimSourceModel"]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
    )


class ClaimSourceModel(Base):
    __tablename__ = "claim_sources"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: prefixed_id("lnk"))
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.id"))

    claim: Mapped[ClaimModel] = relationship(back_populates="source_links")
    source: Mapped[SourceModel] = relationship(back_populates="claim_links")
