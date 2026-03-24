from collections.abc import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from overlay.core.database import get_db_session
from overlay.services.analysis import AnalysisService
from overlay.services.sessions import SessionService
from overlay.storage.repository import ClaimRepository, SessionRepository


def get_analysis_service(request: Request) -> AnalysisService:
    return request.app.state.analysis_service


def get_claim_repository(request: Request) -> ClaimRepository:
    return request.app.state.claim_repository


def get_session_repository(request: Request) -> SessionRepository:
    return request.app.state.session_repository


def get_session_service(request: Request) -> SessionService:
    return request.app.state.session_service


def get_session(request: Request) -> Iterator[Session]:
    yield from get_db_session(request.app.state.session_factory)
