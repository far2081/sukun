"""Authenticated support session management routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.api.dependencies import (
    get_current_user,
    get_db_factory,
    rate_limit_api,
)
from ai_emotional_support_mcp.api.schemas import CreateSessionRequest, SessionResponse
from ai_emotional_support_mcp.db import (
    SessionRepository,
    SupportSession,
    User,
    session_scope,
)

router = APIRouter(
    prefix="/api/v1/sessions",
    tags=["sessions"],
    dependencies=[Depends(rate_limit_api)],
)


def _to_session_response(
    session: SupportSession,
    trial_info: dict[str, object],
) -> SessionResponse:
    return SessionResponse(
        session_id=session.id,
        status=str(trial_info["status"]),
        active=bool(trial_info["active"]),
        language=session.language,
        tone=session.tone,
        journey_phase=session.journey_phase,
        duration_seconds=int(trial_info["duration_seconds"]),  # type: ignore[arg-type]
        trial_limit_seconds=int(trial_info["trial_limit_seconds"]),  # type: ignore[arg-type]
        trial_remaining_seconds=int(trial_info["trial_remaining_seconds"]),  # type: ignore[arg-type]
        trial_exhausted=bool(trial_info["trial_exhausted"]),
    )


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    body: CreateSessionRequest,
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> SessionResponse:
    """Create a new support session owned by the authenticated user."""
    session_id = str(uuid.uuid4())
    with session_scope(db_factory) as db:
        repo = SessionRepository(db)
        session = repo.create_or_get_session(
            session_id=session_id,
            user_id=current_user.id,
            language=body.language,
            tone=body.tone,
            notes=body.notes,
        )
        trial_info = repo.refresh_and_check_trial(session.id)
        return _to_session_response(session, trial_info)


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> list[SessionResponse]:
    """List support sessions belonging to the authenticated user."""
    with session_scope(db_factory) as db:
        repo = SessionRepository(db)
        sessions = repo.list_user_sessions(current_user.id)
        results: list[SessionResponse] = []
        for sess in sessions:
            trial_info = repo.refresh_and_check_trial(sess.id)
            results.append(_to_session_response(sess, trial_info))
        return results


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> SessionResponse:
    """Retrieve a single session owned by the authenticated user."""
    with session_scope(db_factory) as db:
        sess = db.get(SupportSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if sess.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        trial_info = SessionRepository(db).refresh_and_check_trial(sess.id)
        return _to_session_response(sess, trial_info)


@router.post("/{session_id}/close", response_model=SessionResponse)
def close_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> SessionResponse:
    """Close an active session owned by the authenticated user."""
    with session_scope(db_factory) as db:
        sess = db.get(SupportSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if sess.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        trial_info = SessionRepository(db).end_session(sess.id)
        return _to_session_response(sess, trial_info)
