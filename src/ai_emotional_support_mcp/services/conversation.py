"""Application-level conversation service connecting DB, Orchestrator, and AI Router."""

import logging
import os
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.db import (
    ConversationRepository,
    SessionRepository,
    SupportSession,
    TherapeuticMemoryRepository,
    UserRepository,
    session_scope,
)
from ai_emotional_support_mcp.orchestrator import ConversationOrchestrator
from ai_emotional_support_mcp.orchestrator.emotion import assess_emotional_context
from ai_emotional_support_mcp.orchestrator.models import ConversationOrchestrationResult
from ai_emotional_support_mcp.providers import (
    AIProviderRouter,
    ProviderError,
    build_provider_request,
    create_default_router,
)
from ai_emotional_support_mcp.providers.errors import (
    classify_error_category,
    format_http_status,
)

logger = logging.getLogger(__name__)


def _get_history_window() -> int:
    return max(1, int(os.getenv("CONVERSATION_HISTORY_WINDOW", "10")))


def _build_crisis_response(orch: ConversationOrchestrationResult) -> str:
    """Return a deterministic, safe crisis response without relying on an external AI model."""
    category = str(orch.safety.get("category", "SUICIDE_RISK"))
    if category == "VIOLENCE_RISK":
        return (
            "I hear how intense things feel right now, and physical safety for everyone comes first. "
            "Please step away from any immediate risk and contact your local emergency services or a "
            "trusted person who can support you right now. I cannot contact emergency services on your behalf."
        )
    if orch.safety.get("safeguarding_concern"):
        return (
            "Thank you for trusting me with something so difficult, and your safety matters right now. "
            "You do not deserve to be hurt or threatened. If you are in danger, please reach out to your "
            "local emergency services, a trusted person, or a local domestic abuse/safeguarding helpline right now. "
            "I am an AI support tool and cannot contact emergency services on your behalf."
        )
    return (
        "I am really glad you shared this, and your safety matters right now. "
        "Because this sounds serious, please reach out to your local emergency services, a crisis "
        "helpline in your area, or a trusted family member or friend who can be with you right now. "
        "I am an AI support tool and cannot contact emergency services on your behalf, so please "
        "connect with human support immediately."
    )


class ConversationService:
    """Coordinates session validation, safety-first orchestration, AI routing, and persistence."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        router: AIProviderRouter | None = None,
        orchestrator: ConversationOrchestrator | None = None,
        history_window: int | None = None,
    ) -> None:
        self._session_factory = session_factory
        if router is None:
            _, default_router = create_default_router()
            self._router = default_router
        else:
            self._router = router
        self._orchestrator = orchestrator or ConversationOrchestrator()
        self._history_window = history_window or _get_history_window()

    def send_message(
        self,
        user_id: str,
        session_id: str,
        message: str,
        language: str | None = None,
    ) -> dict[str, Any]:
        """Process a user support message end-to-end safely and persistently."""
        clean_user_id = user_id.strip()
        clean_session_id = session_id.strip()
        clean_message = message.strip()

        if not clean_user_id or not clean_session_id or not clean_message:
            return {
                "status": "invalid_input",
                "error": "user_id, session_id, and message must be non-empty.",
            }

        try:
            with session_scope(self._session_factory) as db:
                user_repo = UserRepository(db)
                sess_repo = SessionRepository(db)
                conv_repo = ConversationRepository(db)
                mem_repo = TherapeuticMemoryRepository(db)

                user = user_repo.get_or_create_user(clean_user_id)
                existing_session = db.get(SupportSession, clean_session_id)
                if existing_session is not None and existing_session.user_id != user.id:
                    return {
                        "status": "forbidden",
                        "session_id": clean_session_id,
                        "error": "Session access denied.",
                    }

                session = sess_repo.create_or_get_session(
                    session_id=clean_session_id,
                    user_id=user.id,
                    language=language or "en",
                )
                trial_status = sess_repo.refresh_and_check_trial(clean_session_id)
                if not trial_status["active"]:
                    return {
                        "status": "trial_expired" if trial_status["trial_exhausted"] else "session_inactive",
                        "session_id": clean_session_id,
                        "error": "Your 30-minute free trial session has ended.",
                        "trial_remaining_seconds": 0,
                    }

                resolved_lang = language or session.language
                history_rows = conv_repo.list_messages(
                    clean_session_id, limit=self._history_window
                )
                history = tuple(
                    {"role": row.role, "content": row.content} for row in history_rows
                )
                consent = user_repo.get_consent(user.id)
                has_memory_consent = bool(consent and consent.memory_consent)
                memory_entries = (
                    mem_repo.get_memories(clean_session_id)["entries"]
                    if has_memory_consent
                    else {}
                )
                logging_allowed = bool(consent is None or consent.conversation_logging_consent)
                journey_phase = session.journey_phase
                turn_count = len(history_rows)
        except Exception:
            logger.exception("conversation_service_db_error session_id=%s", clean_session_id)
            return {
                "status": "database_error",
                "session_id": clean_session_id,
                "error": "Unable to access session storage right now.",
            }

        recent_emotions = tuple(
            assess_emotional_context(item["content"]).primary_emotion
            for item in history
            if item.get("role") == "user"
        )[-5:]

        # Safety-first orchestration
        orch = self._orchestrator.run(
            user_message=clean_message,
            language=resolved_lang,
            session_context={
                "session_id": clean_session_id,
                "journey_phase": journey_phase,
                "conversation_turn_count": turn_count,
                "has_authorized_memory": bool(memory_entries),
                "recent_emotions": recent_emotions,
            },
            journey_phase=journey_phase,
        )

        # Crisis safety override: never depend on a normal provider answer
        if orch.safety.get("human_support_required") or orch.response_strategy.safety_override:
            response_text = _build_crisis_response(orch)
            provider_id = "safety_protocol"
            model_id = "deterministic_crisis_policy"
        else:
            ai_request = build_provider_request(
                user_message=clean_message,
                orchestration_result=orch,
                conversation_history=history,
            )
            try:
                ai_response = self._router.route(ai_request)
            except ProviderError as exc:
                logger.warning(
                    "conversation_provider_failed session_id=%s provider_id=%s error_code=%s error_category=%s http_status=%s",
                    clean_session_id,
                    exc.provider_id,
                    exc.code.value,
                    classify_error_category(exc),
                    format_http_status(exc),
                )
                return {
                    "status": "provider_unavailable",
                    "session_id": clean_session_id,
                    "error": "Support AI providers are temporarily unavailable. Please try again shortly.",
                }
            except Exception as exc:
                logger.warning(
                    "conversation_provider_unexpected_error session_id=%s exception_type=%s",
                    clean_session_id,
                    type(exc).__name__,
                )
                return {
                    "status": "provider_unavailable",
                    "session_id": clean_session_id,
                    "error": "Support AI providers are temporarily unavailable. Please try again shortly.",
                }

            if not ai_response.text or not ai_response.text.strip():
                return {
                    "status": "provider_unavailable",
                    "session_id": clean_session_id,
                    "error": "Received an empty response from the support provider. Please try again.",
                }

            response_text = ai_response.text
            provider_id = ai_response.provider_id
            model_id = ai_response.model_id

        # Persist user and assistant messages
        if logging_allowed:
            try:
                with session_scope(self._session_factory) as db:
                    conv_repo = ConversationRepository(db)
                    safety_cat = str(orch.safety.get("category", "NO_SAFETY_CONCERN"))
                    conv_repo.add_message(
                        session_id=clean_session_id,
                        role="user",
                        content=clean_message,
                        language=orch.language_behavior["target_language"],
                        safety_category=safety_cat,
                    )
                    conv_repo.add_message(
                        session_id=clean_session_id,
                        role="assistant",
                        content=response_text,
                        language=orch.language_behavior["target_language"],
                        safety_category=safety_cat,
                    )
            except Exception:
                logger.exception("conversation_message_persist_failed session_id=%s", clean_session_id)
                return {
                    "status": "database_error",
                    "session_id": clean_session_id,
                    "error": "Unable to save conversation messages right now.",
                }

        logger.info(
            "conversation_turn_completed session_id=%s provider_id=%s safety_override=%s",
            clean_session_id,
            provider_id,
            orch.response_strategy.safety_override,
        )

        return {
            "status": "ok",
            "session_id": clean_session_id,
            "response": response_text,
            "language": orch.language_behavior["target_language"],
            "journey_phase": orch.journey_phase,
            "response_mode": orch.response_strategy.primary_mode.value,
            "safety_category": orch.safety["category"],
            "safety_override": orch.response_strategy.safety_override,
            "provider_id": provider_id,
            "model_id": model_id,
            "trial_remaining_seconds": trial_status["trial_remaining_seconds"],
        }
