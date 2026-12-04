"""Groq provider adapter using the official groq Python SDK."""

import logging
import os
import time
import uuid
from collections.abc import Callable
from typing import Any

import groq

from ai_emotional_support_mcp.providers.config import (
    GroqProviderConfig,
    load_groq_config_from_env,
)
from ai_emotional_support_mcp.providers.errors import (
    ProviderError,
    ProviderErrorCode,
    classify_error_category,
    format_http_status,
)
from ai_emotional_support_mcp.providers.instructions import build_therapeutic_system_instruction
from ai_emotional_support_mcp.providers.models import (
    AIRequest,
    AIResponse,
    AIUsage,
    ProviderCapability,
)

logger = logging.getLogger(__name__)

GROQ_PRIVACY_NOTE: str = (
    "Groq Provider Privacy Notice:\n"
    "- Data sent: structured therapeutic context, system instructions, conversation history, "
    "and the user's message.\n"
    "- Sensitivity: emotional support conversations may contain sensitive personal data.\n"
    "- Production requirement: Groq API privacy and data-retention terms must be reviewed and "
    "the production privacy policy finalized before launch.\n"
    "- Disclosure: the application must clearly disclose its AI nature to users."
)


def _build_messages(request: AIRequest) -> list[dict[str, str]]:
    """Build OpenAI-compatible chat messages for Groq."""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": build_therapeutic_system_instruction(request)}
    ]
    for turn in request.conversation_history[-6:]:
        role = "assistant" if turn.get("role") == "assistant" else "user"
        content = turn.get("content", "")
        if content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": request.user_message})
    return messages


def _map_groq_error(exc: Exception, provider_id: str) -> ProviderError:
    """Map groq SDK and transport exceptions to normalized ProviderError."""
    if isinstance(exc, ProviderError):
        return exc

    status_code = getattr(exc, "status_code", None)

    if isinstance(exc, (groq.AuthenticationError, groq.PermissionDeniedError)):
        meta: dict[str, Any] = {"status_code": status_code}
        if isinstance(exc, groq.AuthenticationError) or status_code == 401:
            meta["reason"] = "invalid_api_key"
        return ProviderError(
            code=ProviderErrorCode.AUTHENTICATION_ERROR,
            provider_id=provider_id,
            message="Groq authentication or permission failed.",
            original_error_metadata=meta,
        )

    if isinstance(exc, groq.RateLimitError):
        msg_lower = str(exc).lower()
        code = (
            ProviderErrorCode.QUOTA_EXCEEDED
            if "quota" in msg_lower
            else ProviderErrorCode.RATE_LIMITED
        )
        return ProviderError(
            code=code,
            provider_id=provider_id,
            message="Groq rate limit or quota exceeded.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, groq.NotFoundError):
        return ProviderError(
            code=ProviderErrorCode.MODEL_UNAVAILABLE,
            provider_id=provider_id,
            message="Configured Groq model is unavailable.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, (groq.BadRequestError, groq.UnprocessableEntityError)):
        return ProviderError(
            code=ProviderErrorCode.INVALID_REQUEST,
            provider_id=provider_id,
            message="Groq rejected the request as invalid.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, (groq.APITimeoutError, TimeoutError)):
        return ProviderError(
            code=ProviderErrorCode.TIMEOUT,
            provider_id=provider_id,
            message="Groq request timed out.",
        )

    if isinstance(exc, (groq.APIConnectionError, ConnectionError)):
        return ProviderError(
            code=ProviderErrorCode.CONNECTION_ERROR,
            provider_id=provider_id,
            message="Connection error while reaching Groq API.",
        )

    if isinstance(exc, groq.InternalServerError):
        return ProviderError(
            code=ProviderErrorCode.SERVER_ERROR,
            provider_id=provider_id,
            message="Groq server error.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, groq.APIStatusError):
        status_code = getattr(exc, "status_code", None)
        if status_code in {401, 403}:
            code = ProviderErrorCode.AUTHENTICATION_ERROR
        elif status_code == 429:
            code = ProviderErrorCode.RATE_LIMITED
        elif status_code == 404:
            code = ProviderErrorCode.MODEL_UNAVAILABLE
        elif status_code in {400, 422}:
            code = ProviderErrorCode.INVALID_REQUEST
        elif status_code in {408, 504}:
            code = ProviderErrorCode.TIMEOUT
        elif status_code and status_code >= 500:
            code = ProviderErrorCode.SERVER_ERROR
        else:
            code = ProviderErrorCode.UNKNOWN_PROVIDER_ERROR
        return ProviderError(
            code=code,
            provider_id=provider_id,
            message="Groq API status error.",
            original_error_metadata={"status_code": status_code},
        )

    return ProviderError(
        code=ProviderErrorCode.UNKNOWN_PROVIDER_ERROR,
        provider_id=provider_id,
        message=f"Unexpected Groq provider error: {type(exc).__name__}",
    )


class GroqProvider:
    """Groq implementation of the AIProvider protocol."""

    def __init__(
        self,
        config: GroqProviderConfig | None = None,
        client_factory: Callable[[str, float], Any] | None = None,
    ) -> None:
        self._config = config or load_groq_config_from_env()
        self._client_factory = client_factory
        self._last_usage: dict[str, Any] = {}

    @property
    def provider_id(self) -> str:
        return "groq"

    @property
    def model_id(self) -> str:
        return self._config.model_id

    @property
    def capabilities(self) -> frozenset[ProviderCapability]:
        return frozenset(
            {
                ProviderCapability.TEXT_GENERATION,
                ProviderCapability.STREAMING_TEXT,
                ProviderCapability.STRUCTURED_OUTPUT,
            }
        )

    @property
    def availability(self) -> bool:
        return self._config.enabled and (
            self._client_factory is not None or bool(os.getenv(self._config.api_key_env_var))
        )

    def _create_client(self) -> Any:
        api_key = os.getenv(self._config.api_key_env_var, "").strip()
        if self._client_factory is not None:
            return self._client_factory(api_key, self._config.timeout_seconds)

        if not api_key:
            raise ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id=self.provider_id,
                message=f"Environment variable '{self._config.api_key_env_var}' is not set.",
                original_error_metadata={"reason": "missing_api_key"},
            )

        return groq.Groq(api_key=api_key, timeout=self._config.timeout_seconds)

    def generate_response(self, request: AIRequest) -> AIResponse:
        """Generate a normalized AIResponse via the Groq API."""
        start = time.perf_counter()
        request_id = f"groq-{uuid.uuid4().hex[:12]}"

        try:
            client = self._create_client()
            messages = _build_messages(request)
            raw = client.chat.completions.create(
                model=self._config.model_id,
                messages=messages,
                temperature=self._config.temperature,
                max_tokens=self._config.max_output_tokens,
            )
        except Exception as exc:
            mapped = _map_groq_error(exc, self.provider_id)
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            logger.warning(
                "provider_request_failed provider_id=%s model_id=%s error_code=%s error_category=%s http_status=%s latency_ms=%s",
                self.provider_id,
                self._config.model_id,
                mapped.code.value,
                classify_error_category(mapped),
                format_http_status(mapped),
                latency_ms,
            )
            raise mapped from exc

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        choices = getattr(raw, "choices", None) or []
        text = ""
        finish_reason = "stop"
        if choices:
            message = getattr(choices[0], "message", None)
            text = getattr(message, "content", None) or ""
            raw_reason = getattr(choices[0], "finish_reason", None)
            if raw_reason is not None:
                finish_reason = str(raw_reason).lower()
                if "content_filter" in finish_reason:
                    raise ProviderError(
                        code=ProviderErrorCode.CONTENT_FILTERED,
                        provider_id=self.provider_id,
                        message="Groq response blocked by content filter.",
                    )

        usage_meta = getattr(raw, "usage", None)
        input_tokens = int(getattr(usage_meta, "prompt_tokens", 0) or 0)
        output_tokens = int(getattr(usage_meta, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage_meta, "total_tokens", 0) or (input_tokens + output_tokens))

        usage = AIUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            estimated_cost=0.0,
            currency="USD",
            provider_id=self.provider_id,
            model_id=self._config.model_id,
        )
        self._last_usage = {
            "provider_id": self.provider_id,
            "model_id": self._config.model_id,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
        }

        logger.info(
            "provider_request_succeeded provider_id=%s model_id=%s latency_ms=%s total_tokens=%s",
            self.provider_id,
            self._config.model_id,
            latency_ms,
            total_tokens,
        )

        return AIResponse(
            text=text,
            provider_id=self.provider_id,
            model_id=self._config.model_id,
            finish_reason=finish_reason,
            usage=usage,
            latency_ms=latency_ms,
            request_id=request_id,
            metadata={
                "safety_override": request.safety_context.get("safety_override", False),
                "journey_phase": request.journey_phase,
                "user_language": request.user_language,
            },
        )

    def health_check(self) -> bool:
        return self.availability

    def usage_metadata(self) -> dict[str, Any]:
        return dict(self._last_usage)
