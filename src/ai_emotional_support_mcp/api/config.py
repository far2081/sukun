"""Environment-driven settings for the FastAPI web backend."""

import os
import secrets
from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_EPHEMERAL_DEV_SECRET: str = secrets.token_urlsafe(32)


class WebBackendSettings(BaseSettings):
    """Configuration for the FastAPI web backend."""

    model_config = SettingsConfigDict(env_prefix="WEB_", extra="ignore")

    app_env: str = Field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    api_version: str = "0.1.0"
    jwt_secret_key: str = Field(default="")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        validation_alias=AliasChoices("WEB_CORS_ORIGINS", "WEB_CORS_ALLOWED_ORIGINS"),
    )
    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    cookie_name: str = "support_access_token"
    auth_rate_limit_max_requests: int = 10
    api_rate_limit_max_requests: int = 60
    rate_limit_window_seconds: int = 60

    def resolved_jwt_secret(self) -> str:
        """Return configured JWT secret or an ephemeral dev-only secret."""
        secret = self.jwt_secret_key.strip()
        if self.app_env.lower() == "production":
            if len(secret) < 32:
                raise RuntimeError(
                    "WEB_JWT_SECRET_KEY must be at least 32 characters in production."
                )
            return secret
        return secret or _EPHEMERAL_DEV_SECRET

    def resolved_cors_origins(self) -> list[str]:
        """Return explicit non-wildcard CORS origins (without trailing slashes)."""
        origins = [
            o.strip().rstrip("/")
            for o in self.cors_allowed_origins.split(",")
            if o.strip() and o.strip() != "*"
        ]
        return origins or ["http://localhost:3000"]

    def resolved_cookie_secure(self) -> bool:
        """Use Secure cookies by default outside local development or when SameSite=None."""
        if self.resolved_cookie_samesite() == "none":
            return True
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env.lower() == "production"

    def resolved_cookie_samesite(self) -> str:
        """Return validated SameSite policy ('lax', 'strict', or 'none')."""
        val = self.cookie_samesite.strip().lower()
        return val if val in {"lax", "strict", "none"} else "lax"


@lru_cache(maxsize=1)
def get_web_settings() -> WebBackendSettings:
    """Return cached WebBackendSettings instance."""
    return WebBackendSettings()
