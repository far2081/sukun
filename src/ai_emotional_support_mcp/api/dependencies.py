"""FastAPI dependency providers for DB, auth, rate limiting, and ConversationService."""

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.api.config import WebBackendSettings, get_web_settings
from ai_emotional_support_mcp.api.services.authentication import (
    SlidingWindowRateLimiter,
    TokenRevocationStore,
    decode_access_token,
)
from ai_emotional_support_mcp.db import (
    User,
    UserRepository,
    create_db_engine,
    create_session_factory,
    get_database_url,
    init_db,
    session_scope,
)
from ai_emotional_support_mcp.services import ConversationService, STTService

_REVOCATION_STORE = TokenRevocationStore()
_RATE_LIMITER = SlidingWindowRateLimiter()
_DB_FACTORY: sessionmaker[Session] | None = None
_DB_URL: str | None = None


def get_revocation_store() -> TokenRevocationStore:
    return _REVOCATION_STORE


def get_rate_limiter() -> SlidingWindowRateLimiter:
    return _RATE_LIMITER


def get_db_factory() -> sessionmaker[Session]:
    """Return a lazily initialized SQLAlchemy session factory."""
    global _DB_FACTORY, _DB_URL
    url = get_database_url()
    if _DB_FACTORY is None or _DB_URL != url:
        engine = create_db_engine(url)
        init_db(engine)
        _DB_FACTORY = create_session_factory(engine)
        _DB_URL = url
    return _DB_FACTORY


def reset_backend_state() -> None:
    """Reset cached DB factory and rate limiter (used in isolated tests)."""
    global _DB_FACTORY, _DB_URL
    _DB_FACTORY = None
    _DB_URL = None
    _RATE_LIMITER.reset()


def get_conversation_service(
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> ConversationService:
    """Build ConversationService backed by the shared DB session factory."""
    return ConversationService(session_factory=db_factory)


def get_stt_service() -> STTService:
    """Build STTService for in-memory speech transcription."""
    return STTService()


def _extract_token(request: Request, settings: WebBackendSettings) -> str | None:
    cookie_token = request.cookies.get(settings.cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def rate_limit_auth(
    request: Request,
    settings: WebBackendSettings = Depends(get_web_settings),
    limiter: SlidingWindowRateLimiter = Depends(get_rate_limiter),
) -> None:
    """Enforce rate limiting on authentication endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"auth:{client_ip}"
    if not limiter.allow(
        key,
        max_requests=settings.auth_rate_limit_max_requests,
        window_seconds=settings.rate_limit_window_seconds,
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again later.",
        )


def rate_limit_api(
    request: Request,
    settings: WebBackendSettings = Depends(get_web_settings),
    limiter: SlidingWindowRateLimiter = Depends(get_rate_limiter),
) -> None:
    """Enforce baseline rate limiting on API endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"api:{client_ip}"
    if not limiter.allow(
        key,
        max_requests=settings.api_rate_limit_max_requests,
        window_seconds=settings.rate_limit_window_seconds,
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again shortly.",
        )


def get_current_user_and_jti(
    request: Request,
    settings: WebBackendSettings = Depends(get_web_settings),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
    revocation_store: TokenRevocationStore = Depends(get_revocation_store),
) -> tuple[User, str]:
    """Validate access token and return the authenticated active User and token JTI."""
    token = _extract_token(request, settings)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(
            token,
            secret_key=settings.resolved_jwt_secret(),
            algorithm=settings.jwt_algorithm,
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    user_id = str(payload.get("sub", ""))
    jti = str(payload.get("jti", ""))
    if not user_id or not jti or revocation_store.is_revoked(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked authentication token.",
        )

    with session_scope(db_factory) as db:
        user = UserRepository(db).get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
            )
        db.expunge(user)
        return user, jti


def get_current_user(
    user_and_jti: tuple[User, str] = Depends(get_current_user_and_jti),
) -> User:
    """Return the authenticated User."""
    return user_and_jti[0]
