"""FastAPI web backend application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_emotional_support_mcp.api.config import get_web_settings
from ai_emotional_support_mcp.api.mcp_http import AuthenticatedMCPASGIApp
from ai_emotional_support_mcp.api.middleware import SecurityHeadersAndRequestIDMiddleware
from ai_emotional_support_mcp.api.routes import (
    auth_router,
    conversations_router,
    health_router,
    sessions_router,
)
from ai_emotional_support_mcp.server import mcp

load_dotenv()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage MCP StreamableHTTPSessionManager lifecycle alongside FastAPI."""
    async with mcp.session_manager.run():
        yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI web backend application."""
    settings = get_web_settings()

    application = FastAPI(
        title="AI Emotional Support Web API",
        version=settings.api_version,
        description=(
            "FastAPI web backend foundation integrating authentication, session/trial "
            "management, and safety-first ConversationService orchestration."
        ),
        lifespan=_lifespan,
    )

    application.add_middleware(SecurityHeadersAndRequestIDMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.resolved_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @application.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, _exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "")
        logger.error("unhandled_api_error request_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error.", "request_id": request_id},
        )

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(sessions_router)
    application.include_router(conversations_router)

    # Mount authenticated Streamable HTTP MCP transport at /mcp (no 307 redirect).
    mcp_starlette = mcp.streamable_http_app(streamable_http_path="/mcp")
    application.mount("/", AuthenticatedMCPASGIApp(mcp_starlette))

    return application


app = create_app()
