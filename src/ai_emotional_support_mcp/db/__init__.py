"""Persistent SQLite/SQLAlchemy 2.x database layer."""

from ai_emotional_support_mcp.db.config import (
    DEFAULT_DATABASE_URL,
    DEFAULT_FREE_TRIAL_MINUTES,
    get_database_url,
    get_free_trial_seconds,
)
from ai_emotional_support_mcp.db.engine import (
    create_db_engine,
    create_session_factory,
    init_db,
    session_scope,
)
from ai_emotional_support_mcp.db.models import (
    Base,
    Conversation,
    ConversationMessage,
    SessionUsageRecord,
    SupportSession,
    TherapeuticMemory,
    User,
    UserConsentPreference,
)
from ai_emotional_support_mcp.db.repositories import (
    ConversationRepository,
    SessionRepository,
    TherapeuticMemoryRepository,
    UserRepository,
)

__all__ = [
    "Base",
    "Conversation",
    "ConversationMessage",
    "ConversationRepository",
    "DEFAULT_DATABASE_URL",
    "DEFAULT_FREE_TRIAL_MINUTES",
    "SessionRepository",
    "SessionUsageRecord",
    "SupportSession",
    "TherapeuticMemory",
    "TherapeuticMemoryRepository",
    "User",
    "UserConsentPreference",
    "UserRepository",
    "create_db_engine",
    "create_session_factory",
    "get_database_url",
    "get_free_trial_seconds",
    "init_db",
    "session_scope",
]
