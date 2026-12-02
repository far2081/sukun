"""FastAPI route modules package."""

from ai_emotional_support_mcp.api.routes.auth import router as auth_router
from ai_emotional_support_mcp.api.routes.conversations import router as conversations_router
from ai_emotional_support_mcp.api.routes.health import router as health_router
from ai_emotional_support_mcp.api.routes.sessions import router as sessions_router

__all__ = [
    "auth_router",
    "conversations_router",
    "health_router",
    "sessions_router",
]
