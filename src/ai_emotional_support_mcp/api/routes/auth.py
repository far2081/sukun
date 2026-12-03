"""Authentication routes (register, login, logout, current user)."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.api.config import WebBackendSettings, get_web_settings
from ai_emotional_support_mcp.api.dependencies import (
    get_current_user,
    get_current_user_and_jti,
    get_db_factory,
    get_revocation_store,
    rate_limit_auth,
)
from ai_emotional_support_mcp.api.schemas import (
    AuthUserResponse,
    LoginRequest,
    RegisterRequest,
)
from ai_emotional_support_mcp.api.services import (
    TokenRevocationStore,
    create_access_token,
    hash_password,
    verify_password,
)
from ai_emotional_support_mcp.db import User, UserRepository, session_scope

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_auth_cookie(
    response: Response,
    token: str,
    settings: WebBackendSettings,
) -> None:
    samesite = settings.resolved_cookie_samesite()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        secure=settings.resolved_cookie_secure(),
        samesite=samesite,  # type: ignore[arg-type]
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post(
    "/register",
    response_model=AuthUserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def register(
    body: RegisterRequest,
    response: Response,
    settings: WebBackendSettings = Depends(get_web_settings),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> AuthUserResponse:
    """Register a new user with Argon2-hashed password and HttpOnly session cookie."""
    secret_key = settings.resolved_jwt_secret()
    with session_scope(db_factory) as db:
        repo = UserRepository(db)
        if repo.get_by_email(body.email) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        user = repo.create_registered_user(
            email=body.email,
            password_hash=hash_password(body.password),
        )
        user_id = user.id
        user_email = user.email

    token, _ = create_access_token(
        user_id=user_id,
        secret_key=secret_key,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.access_token_expire_minutes,
    )
    _set_auth_cookie(response, token, settings)
    return AuthUserResponse(user_id=user_id, email=user_email, message="Registered successfully.")


@router.post(
    "/login",
    response_model=AuthUserResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login(
    body: LoginRequest,
    response: Response,
    settings: WebBackendSettings = Depends(get_web_settings),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> AuthUserResponse:
    """Authenticate a user and set an HttpOnly access cookie."""
    with session_scope(db_factory) as db:
        user = UserRepository(db).get_by_email(body.email)
        if user is None or not user.password_hash or not verify_password(body.password, user.password_hash):
            # Generic failure message prevents account enumeration.
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        user_id = user.id
        user_email = user.email

    token, _ = create_access_token(
        user_id=user_id,
        secret_key=settings.resolved_jwt_secret(),
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.access_token_expire_minutes,
    )
    _set_auth_cookie(response, token, settings)
    return AuthUserResponse(user_id=user_id, email=user_email, message="Logged in successfully.")


@router.post("/logout", response_model=AuthUserResponse)
def logout(
    response: Response,
    user_and_jti: tuple[User, str] = Depends(get_current_user_and_jti),
    settings: WebBackendSettings = Depends(get_web_settings),
    revocation_store: TokenRevocationStore = Depends(get_revocation_store),
) -> AuthUserResponse:
    """Revoke the current access token and clear the authentication cookie."""
    user, jti = user_and_jti
    revocation_store.revoke(jti)
    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        samesite=settings.resolved_cookie_samesite(),  # type: ignore[arg-type]
        secure=settings.resolved_cookie_secure(),
    )
    return AuthUserResponse(user_id=user.id, email=user.email, message="Logged out successfully.")


@router.get("/me", response_model=AuthUserResponse)
def me(current_user: User = Depends(get_current_user)) -> AuthUserResponse:
    """Return the currently authenticated user."""
    return AuthUserResponse(
        user_id=current_user.id,
        email=current_user.email,
        message="Authenticated.",
    )
