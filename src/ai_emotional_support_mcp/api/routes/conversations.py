"""Authenticated conversation routes backed by ConversationService."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.api.dependencies import (
    get_conversation_service,
    get_current_user,
    get_db_factory,
    get_stt_service,
    rate_limit_api,
)
from ai_emotional_support_mcp.api.schemas import (
    ConversationHistoryResponse,
    ConversationMessageItem,
    SendMessageRequest,
    SendMessageResponse,
    VoiceTurnResponse,
)
from ai_emotional_support_mcp.db import (
    ConversationRepository,
    SessionRepository,
    SupportSession,
    User,
    session_scope,
)
from ai_emotional_support_mcp.providers.errors import ProviderError, ProviderErrorCode
from ai_emotional_support_mcp.services import ConversationService, STTService

router = APIRouter(
    prefix="/api/v1/sessions/{session_id}",
    tags=["conversations"],
    dependencies=[Depends(rate_limit_api)],
)


@router.post("/messages", response_model=SendMessageResponse)
def send_message(
    session_id: str,
    body: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
    service: ConversationService = Depends(get_conversation_service),
) -> SendMessageResponse:
    """Send a user message through safety-first orchestration and the AI provider router."""
    with session_scope(db_factory) as db:
        sess = db.get(SupportSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if sess.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    result = service.send_message(
        user_id=current_user.id,
        session_id=session_id,
        message=body.message,
        language=body.language,
    )

    res_status = result.get("status")
    if res_status == "forbidden":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if res_status in {"trial_expired", "session_inactive"}:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=result.get("error", "Trial session has ended."),
        )
    if res_status == "invalid_input":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=result.get("error", "Invalid message input."),
        )
    if res_status in {"provider_unavailable", "database_error"}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=result.get("error", "Service temporarily unavailable."),
        )

    return SendMessageResponse(
        status=str(result["status"]),
        session_id=str(result["session_id"]),
        response=str(result["response"]),
        language=str(result["language"]),
        journey_phase=str(result["journey_phase"]),
        response_mode=str(result["response_mode"]),
        safety_category=str(result["safety_category"]),
        safety_override=bool(result["safety_override"]),
        trial_remaining_seconds=int(result["trial_remaining_seconds"]),
    )


@router.get("/messages", response_model=ConversationHistoryResponse)
def get_messages(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> ConversationHistoryResponse:
    """List persisted conversation messages for an owned session."""
    with session_scope(db_factory) as db:
        sess = db.get(SupportSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if sess.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

        rows = ConversationRepository(db).list_messages(session_id)
        items = [
            ConversationMessageItem(
                id=row.id,
                role=row.role,
                content=row.content,
                language=row.language,
                safety_category=row.safety_category,
                created_at=row.created_at,
            )
            for row in rows
        ]
        return ConversationHistoryResponse(session_id=session_id, messages=items)


@router.post("/voice", response_model=VoiceTurnResponse)
async def send_voice_turn(
    session_id: str,
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
    service: ConversationService = Depends(get_conversation_service),
    stt_service: STTService = Depends(get_stt_service),
) -> VoiceTurnResponse:
    """Process a voice utterance: STT -> ConversationService (safety + AI) -> text for TTS."""
    with session_scope(db_factory) as db:
        sess = db.get(SupportSession, session_id)
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if sess.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
        trial_info = SessionRepository(db).refresh_and_check_trial(sess.id)
        if not trial_info["active"]:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Your 30-minute free trial session has ended.",
            )
        resolved_lang = language or sess.language

    audio_bytes = await audio.read()
    try:
        transcript = stt_service.transcribe_audio(
            audio_bytes=audio_bytes,
            filename=audio.filename or "utterance.webm",
            language=resolved_lang,
        )
    except ProviderError as exc:
        if exc.code == ProviderErrorCode.INVALID_REQUEST:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No valid audio was detected. Please try speaking again.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice transcription is temporarily unavailable. You can continue using text.",
        ) from exc

    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No speech was detected in the recording. Please try again or use text.",
        )

    result = service.send_message(
        user_id=current_user.id,
        session_id=session_id,
        message=transcript,
        language=resolved_lang,
    )
    res_status = result.get("status")
    if res_status == "forbidden":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if res_status in {"trial_expired", "session_inactive"}:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=result.get("error", "Trial session has ended."),
        )
    if res_status in {"provider_unavailable", "database_error"}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=result.get("error", "Service temporarily unavailable."),
        )

    return VoiceTurnResponse(
        status=str(result["status"]),
        session_id=str(result["session_id"]),
        transcript=transcript,
        response=str(result["response"]),
        language=str(result["language"]),
        journey_phase=str(result["journey_phase"]),
        response_mode=str(result["response_mode"]),
        safety_category=str(result["safety_category"]),
        safety_override=bool(result["safety_override"]),
        trial_remaining_seconds=int(result["trial_remaining_seconds"]),
    )
