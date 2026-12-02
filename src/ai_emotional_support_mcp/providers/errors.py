"""Normalized provider error classification and fallback rules."""

from enum import StrEnum
from typing import Any


class ProviderErrorCode(StrEnum):
    """Normalized error categories across AI providers."""

    AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
    INVALID_REQUEST = "INVALID_REQUEST"
    RATE_LIMITED = "RATE_LIMITED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    TIMEOUT = "TIMEOUT"
    CONNECTION_ERROR = "CONNECTION_ERROR"
    SERVER_ERROR = "SERVER_ERROR"
    CONTENT_FILTERED = "CONTENT_FILTERED"
    UNKNOWN_PROVIDER_ERROR = "UNKNOWN_PROVIDER_ERROR"


FALLBACK_ALLOWED_CODES: frozenset[ProviderErrorCode] = frozenset(
    {
        ProviderErrorCode.RATE_LIMITED,
        ProviderErrorCode.QUOTA_EXCEEDED,
        ProviderErrorCode.MODEL_UNAVAILABLE,
        ProviderErrorCode.TIMEOUT,
        ProviderErrorCode.CONNECTION_ERROR,
        ProviderErrorCode.SERVER_ERROR,
    }
)


class ProviderError(Exception):
    """Normalized exception raised by AI providers and the router."""

    def __init__(
        self,
        code: ProviderErrorCode,
        provider_id: str,
        message: str = "",
        retryable: bool | None = None,
        fallback_allowed: bool | None = None,
        retry_after: float | None = None,
        original_error_metadata: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.provider_id = provider_id
        self.fallback_allowed = (
            fallback_allowed if fallback_allowed is not None else code in FALLBACK_ALLOWED_CODES
        )
        self.retryable = retryable if retryable is not None else self.fallback_allowed
        self.retry_after = retry_after
        self.original_error_metadata = original_error_metadata or {}
        super().__init__(message or f"[{provider_id}] {code.value}")
