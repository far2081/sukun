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


_ERROR_CATEGORY_BY_CODE: dict[ProviderErrorCode, str] = {
    ProviderErrorCode.AUTHENTICATION_ERROR: "authentication_error",
    ProviderErrorCode.INVALID_REQUEST: "invalid_request",
    ProviderErrorCode.RATE_LIMITED: "rate_limit",
    ProviderErrorCode.QUOTA_EXCEEDED: "quota_exceeded",
    ProviderErrorCode.MODEL_UNAVAILABLE: "model_error",
    ProviderErrorCode.TIMEOUT: "timeout",
    ProviderErrorCode.CONNECTION_ERROR: "network_error",
    ProviderErrorCode.SERVER_ERROR: "server_error",
    ProviderErrorCode.CONTENT_FILTERED: "content_filtered",
    ProviderErrorCode.UNKNOWN_PROVIDER_ERROR: "provider_error",
}


def extract_http_status(error: ProviderError) -> int | None:
    """Return the provider HTTP status code if present and numeric."""
    status = error.original_error_metadata.get("status_code")
    if isinstance(status, int) and not isinstance(status, bool):
        return status
    return None


def format_http_status(error: ProviderError) -> str:
    """Return a log-safe HTTP status string ('none' when unavailable)."""
    status = extract_http_status(error)
    return str(status) if status is not None else "none"


def classify_error_category(error: ProviderError) -> str:
    """Return a sanitized diagnostic error category for structured logging."""
    reason = error.original_error_metadata.get("reason")
    if reason == "missing_api_key":
        return "missing_api_key"
    if reason == "invalid_api_key":
        return "invalid_api_key"
    if error.code == ProviderErrorCode.AUTHENTICATION_ERROR and extract_http_status(error) == 401:
        return "invalid_api_key"
    return _ERROR_CATEGORY_BY_CODE.get(error.code, "provider_error")
