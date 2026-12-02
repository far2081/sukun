"""Repository classes for users, sessions, conversations, memory, and trial usage."""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_emotional_support_mcp.db.config import get_free_trial_seconds
from ai_emotional_support_mcp.db.models import (
    Conversation,
    ConversationMessage,
    SessionUsageRecord,
    SupportSession,
    TherapeuticMemory,
    User,
    UserConsentPreference,
)

_FORBIDDEN_MEMORY_KEYS: frozenset[str] = frozenset(
    {"password", "api_key", "secret", "token", "private_key", "credit_card"}
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


class UserRepository:
    """Manages users, consent preferences, and full user data deletion."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: str) -> User | None:
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        normalized = email.strip().lower()
        return self._db.scalar(select(User).where(User.email == normalized))

    def create_registered_user(self, email: str, password_hash: str) -> User:
        normalized = email.strip().lower()
        user = User(email=normalized, password_hash=password_hash, is_active=True)
        self._db.add(user)
        self._db.flush()
        self._db.add(UserConsentPreference(user_id=user.id, memory_consent=False))
        self._db.flush()
        return user

    def get_or_create_user(self, external_ref: str) -> User:
        user = self._db.get(User, external_ref)
        if user is None:
            user = self._db.scalar(select(User).where(User.external_ref == external_ref))
        if user is None:
            user = User(external_ref=external_ref)
            self._db.add(user)
            self._db.flush()
            self._db.add(UserConsentPreference(user_id=user.id, memory_consent=False))
            self._db.flush()
        return user

    def get_consent(self, user_id: str) -> UserConsentPreference | None:
        return self._db.scalar(
            select(UserConsentPreference).where(UserConsentPreference.user_id == user_id)
        )

    def set_consent(
        self,
        user_id: str,
        memory_consent: bool | None = None,
        conversation_logging_consent: bool | None = None,
        retention_days: int | None = None,
    ) -> UserConsentPreference:
        pref = self.get_consent(user_id)
        if pref is None:
            pref = UserConsentPreference(user_id=user_id)
            self._db.add(pref)
        if memory_consent is not None:
            pref.memory_consent = memory_consent
        if conversation_logging_consent is not None:
            pref.conversation_logging_consent = conversation_logging_consent
        if retention_days is not None:
            pref.retention_days = max(1, retention_days)
        self._db.flush()
        return pref

    def delete_user_data(self, user_id: str) -> bool:
        user = self._db.get(User, user_id)
        if user is None:
            return False
        self._db.delete(user)
        self._db.flush()
        return True


class SessionRepository:
    """Manages persistent support sessions, server-side timer, and 30-min trial enforcement."""

    def __init__(self, db: Session, trial_limit_seconds: int | None = None) -> None:
        self._db = db
        self._trial_limit_seconds = trial_limit_seconds or get_free_trial_seconds()

    def create_or_get_session(
        self,
        session_id: str,
        user_id: str | None = None,
        language: str = "en",
        tone: str = "warm",
        notes: str = "",
        now: datetime | None = None,
    ) -> SupportSession:
        existing = self._db.get(SupportSession, session_id)
        if existing is not None:
            return existing

        current = now or _utc_now()
        if user_id is None:
            user = UserRepository(self._db).get_or_create_user(f"session-user:{session_id}")
            user_id = user.id

        session = SupportSession(
            id=session_id,
            user_id=user_id,
            status="active",
            language=language,
            tone=tone,
            notes=notes,
            started_at=current,
            expires_at=current + timedelta(seconds=self._trial_limit_seconds),
            duration_seconds=0,
        )
        self._db.add(session)
        self._db.flush()

        usage = SessionUsageRecord(
            user_id=user_id,
            session_id=session.id,
            trial_limit_seconds=self._trial_limit_seconds,
            used_seconds=0,
            trial_exhausted=False,
            last_tick_at=current,
        )
        self._db.add(usage)
        self._db.flush()
        return session

    def get_session_context(self, session_id: str) -> dict[str, Any]:
        session = self._db.get(SupportSession, session_id)
        if session is None:
            return {
                "session_id": session_id,
                "language": "en",
                "tone": "warm",
                "journey_phase": "Emotional Safety",
                "notes": "",
                "persisted": False,
                "is_placeholder": False,
            }
        return {
            "session_id": session.id,
            "user_id": session.user_id,
            "language": session.language,
            "tone": session.tone,
            "journey_phase": session.journey_phase,
            "notes": session.notes,
            "status": session.status,
            "persisted": True,
            "is_placeholder": False,
        }

    def save_session_context(
        self,
        session_id: str,
        language: str = "en",
        tone: str = "warm",
        notes: str = "",
        journey_phase: str | None = None,
    ) -> dict[str, Any]:
        session = self.create_or_get_session(
            session_id=session_id, language=language, tone=tone, notes=notes
        )
        session.language = language
        session.tone = tone
        session.notes = notes
        if journey_phase:
            session.journey_phase = journey_phase
        self._db.flush()
        return {"status": "saved", "context": self.get_session_context(session_id)}

    def refresh_and_check_trial(
        self,
        session_id: str,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Advance server-side timer and enforce the 30-minute free trial limit."""
        session = self._db.get(SupportSession, session_id)
        if session is None:
            return {
                "session_id": session_id,
                "active": False,
                "status": "not_found",
                "duration_seconds": 0,
                "trial_remaining_seconds": self._trial_limit_seconds,
                "trial_exhausted": False,
            }

        usage = session.usage_record
        if usage is None:
            usage = SessionUsageRecord(
                user_id=session.user_id,
                session_id=session.id,
                trial_limit_seconds=self._trial_limit_seconds,
                used_seconds=session.duration_seconds,
                trial_exhausted=False,
                last_tick_at=_ensure_utc(session.started_at),
            )
            self._db.add(usage)
            self._db.flush()

        current = _ensure_utc(now or _utc_now())
        if session.status == "active":
            last_tick = _ensure_utc(usage.last_tick_at)
            elapsed = max(0, int((current - last_tick).total_seconds()))
            if elapsed > 0:
                usage.used_seconds += elapsed
                session.duration_seconds = usage.used_seconds
                usage.last_tick_at = current

            if usage.used_seconds >= usage.trial_limit_seconds:
                usage.used_seconds = usage.trial_limit_seconds
                session.duration_seconds = usage.trial_limit_seconds
                usage.trial_exhausted = True
                session.status = "expired"
                session.ended_at = current

        self._db.flush()
        remaining = max(0, usage.trial_limit_seconds - usage.used_seconds)
        return {
            "session_id": session.id,
            "active": session.status == "active",
            "status": session.status,
            "duration_seconds": session.duration_seconds,
            "trial_limit_seconds": usage.trial_limit_seconds,
            "trial_remaining_seconds": remaining,
            "trial_exhausted": usage.trial_exhausted,
        }

    def end_session(self, session_id: str, now: datetime | None = None) -> dict[str, Any]:
        status = self.refresh_and_check_trial(session_id, now=now)
        session = self._db.get(SupportSession, session_id)
        if session is not None and session.status == "active":
            session.status = "ended"
            session.ended_at = _ensure_utc(now or _utc_now())
            self._db.flush()
            status["active"] = False
            status["status"] = "ended"
        return status

    def list_user_sessions(self, user_id: str) -> list[SupportSession]:
        stmt = (
            select(SupportSession)
            .where(SupportSession.user_id == user_id)
            .order_by(SupportSession.created_at.desc())
        )
        return list(self._db.scalars(stmt).all())


class ConversationRepository:
    """Manages persistent conversations and messages."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_or_create_conversation(self, session_id: str) -> Conversation:
        conv = self._db.scalar(
            select(Conversation).where(Conversation.session_id == session_id)
        )
        if conv is not None:
            return conv

        session = SessionRepository(self._db).create_or_get_session(session_id)
        conv = Conversation(session_id=session.id, user_id=session.user_id)
        self._db.add(conv)
        self._db.flush()
        return conv

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        language: str = "en",
        safety_category: str = "NO_SAFETY_CONCERN",
    ) -> ConversationMessage:
        conv = self.get_or_create_conversation(session_id)
        msg = ConversationMessage(
            conversation_id=conv.id,
            session_id=session_id,
            role=role,
            content=content,
            language=language,
            safety_category=safety_category,
        )
        self._db.add(msg)
        self._db.flush()
        return msg

    def list_messages(self, session_id: str, limit: int = 50) -> list[ConversationMessage]:
        stmt = (
            select(ConversationMessage)
            .where(ConversationMessage.session_id == session_id)
            .order_by(ConversationMessage.created_at.asc())
            .limit(limit)
        )
        return list(self._db.scalars(stmt).all())


class TherapeuticMemoryRepository:
    """Manages minimal, consent-gated therapeutic memories."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_memories(self, session_id: str) -> dict[str, Any]:
        session = self._db.get(SupportSession, session_id)
        if session is None:
            return {"session_id": session_id, "entries": {}, "is_placeholder": False}

        rows = self._db.scalars(
            select(TherapeuticMemory).where(TherapeuticMemory.user_id == session.user_id)
        ).all()
        return {
            "session_id": session_id,
            "entries": {row.memory_key: row.memory_value for row in rows},
            "is_placeholder": False,
        }

    def count_memories(self, session_id: str) -> int:
        session = self._db.get(SupportSession, session_id)
        if session is None:
            return 0
        rows = self._db.scalars(
            select(TherapeuticMemory).where(TherapeuticMemory.user_id == session.user_id)
        ).all()
        return len(rows)

    def update_memory(
        self,
        session_id: str,
        key: str,
        value: str,
        consent_granted: bool | None = None,
    ) -> dict[str, Any]:
        normalized_key = key.strip().lower()
        if any(bad in normalized_key for bad in _FORBIDDEN_MEMORY_KEYS):
            return {
                "status": "rejected_sensitive_key",
                "session_id": session_id,
                "key": key,
            }

        session = SessionRepository(self._db).create_or_get_session(session_id)
        user_repo = UserRepository(self._db)
        if consent_granted is not None:
            user_repo.set_consent(session.user_id, memory_consent=consent_granted)

        pref = user_repo.get_consent(session.user_id)
        if pref is None or not pref.memory_consent:
            return {
                "status": "consent_required",
                "session_id": session_id,
                "key": key,
            }

        existing = self._db.scalar(
            select(TherapeuticMemory).where(
                TherapeuticMemory.user_id == session.user_id,
                TherapeuticMemory.memory_key == key,
            )
        )
        if existing is None:
            entry = TherapeuticMemory(
                user_id=session.user_id,
                session_id=session.id,
                memory_key=key,
                memory_value=value,
                consent_verified=True,
            )
            self._db.add(entry)
        else:
            existing.memory_value = value
            existing.session_id = session.id
            existing.consent_verified = True

        self._db.flush()
        return {
            "status": "updated",
            "session_id": session_id,
            "key": key,
            "value": value,
        }

    def delete_memory(self, session_id: str, key: str | None = None) -> dict[str, Any]:
        session = self._db.get(SupportSession, session_id)
        if session is None:
            return {"status": "not_found", "session_id": session_id}

        if key is None:
            rows = self._db.scalars(
                select(TherapeuticMemory).where(TherapeuticMemory.user_id == session.user_id)
            ).all()
            if not rows:
                return {"status": "not_found", "session_id": session_id}
            for row in rows:
                self._db.delete(row)
            self._db.flush()
            return {"status": "cleared", "session_id": session_id}

        row = self._db.scalar(
            select(TherapeuticMemory).where(
                TherapeuticMemory.user_id == session.user_id,
                TherapeuticMemory.memory_key == key,
            )
        )
        if row is None:
            return {"status": "key_not_found", "session_id": session_id, "key": key}
        self._db.delete(row)
        self._db.flush()
        return {"status": "deleted", "session_id": session_id, "key": key}
