"""Pydantic API schemas package."""

from ai_emotional_support_mcp.api.schemas.auth import (
    AuthUserResponse,
    LoginRequest,
    RegisterRequest,
)
from ai_emotional_support_mcp.api.schemas.conversations import (
    ConversationHistoryResponse,
    ConversationMessageItem,
    SendMessageRequest,
    SendMessageResponse,
    VoiceTurnResponse,
)
from ai_emotional_support_mcp.api.schemas.sessions import (
    CreateSessionRequest,
    SessionResponse,
)

__all__ = [
    "AuthUserResponse",
    "ConversationHistoryResponse",
    "ConversationMessageItem",
    "CreateSessionRequest",
    "LoginRequest",
    "RegisterRequest",
    "SendMessageRequest",
    "SendMessageResponse",
    "SessionResponse",
    "VoiceTurnResponse",
]
