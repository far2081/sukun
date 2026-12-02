"""Authenticated ASGI wrapper for MCP Streamable HTTP transport."""

import json
from contextvars import ContextVar
from typing import Any

import jwt
from starlette.types import ASGIApp, Receive, Scope, Send

from ai_emotional_support_mcp.api.config import get_web_settings
from ai_emotional_support_mcp.api.dependencies import (
    get_db_factory,
    get_revocation_store,
)
from ai_emotional_support_mcp.api.services.authentication import decode_access_token
from ai_emotional_support_mcp.db import UserRepository, session_scope

# Populated only during authenticated Streamable HTTP MCP requests; None in STDIO mode.
CURRENT_MCP_AUTH_USER_ID: ContextVar[str | None] = ContextVar(
    "CURRENT_MCP_AUTH_USER_ID", default=None
)


def _extract_bearer_or_cookie(headers: list[tuple[bytes, bytes]], cookie_name: str) -> str | None:
    header_map = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in headers}
    auth = header_map.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()

    raw_cookie = header_map.get("cookie", "")
    for part in raw_cookie.split(";"):
        if "=" in part:
            name, val = part.strip().split("=", 1)
            if name == cookie_name and val:
                return val
    return None


async def _send_unauthorized(send: Send, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class AuthenticatedMCPASGIApp:
    """ASGI middleware enforcing JWT/cookie authentication on the /mcp endpoint."""

    def __init__(self, mcp_asgi_app: ASGIApp) -> None:
        self._app = mcp_asgi_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        settings = get_web_settings()
        token = _extract_bearer_or_cookie(
            list(scope.get("headers", [])),
            settings.cookie_name,
        )
        if not token:
            await _send_unauthorized(send, "Authentication required for MCP endpoint.")
            return

        try:
            payload: dict[str, Any] = decode_access_token(
                token,
                secret_key=settings.resolved_jwt_secret(),
                algorithm=settings.jwt_algorithm,
            )
        except jwt.PyJWTError:
            await _send_unauthorized(send, "Invalid or expired authentication token.")
            return

        user_id = str(payload.get("sub", ""))
        jti = str(payload.get("jti", ""))
        if not user_id or not jti or get_revocation_store().is_revoked(jti):
            await _send_unauthorized(send, "Invalid or revoked authentication token.")
            return

        with session_scope(get_db_factory()) as db:
            user = UserRepository(db).get_by_id(user_id)
            if user is None or not user.is_active:
                await _send_unauthorized(send, "Authentication required for MCP endpoint.")
                return

        ctx_token = CURRENT_MCP_AUTH_USER_ID.set(user_id)
        try:
            await self._app(scope, receive, send)
        finally:
            CURRENT_MCP_AUTH_USER_ID.reset(ctx_token)
