"""Google Gemini provider adapter using the official google-genai SDK."""

import logging
import os
import time
import uuid
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from ai_emotional_support_mcp.providers.config import (
    GeminiProviderConfig,
    load_gemini_config_from_env,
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

GEMINI_PRIVACY_NOTE: str = (
    "Gemini Provider Privacy Notice:\n"
    "- Data sent: structured therapeutic context, system instructions, conversation history, "
    "and the user's message.\n"
    "- Sensitivity: emotional support conversations may contain sensitive personal data.\n"
    "- Production requirement: Google Gemini API privacy and data-retention terms must be "
    "reviewed and the production privacy policy finalized before launch.\n"
    "- Disclosure: the application must clearly disclose its AI nature to users."
)


def _build_system_instruction(request: AIRequest) -> str:
    """Build concise therapeutic system instructions from orchestration context."""
    return build_therapeutic_system_instruction(request)


def _build_contents(request: AIRequest) -> list[dict[str, Any]]:
    """Build Gemini contents list from conversation history and current message."""
    contents: list[dict[str, Any]] = []
    for turn in request.conversation_history[-6:]:
        role = "model" if turn.get("role") == "assistant" else "user"
        text = turn.get("content", "")
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": request.user_message}]})
    return contents


def _map_gemini_error(exc: Exception, provider_id: str) -> ProviderError:
    """Map google-genai and transport exceptions to normalized ProviderError."""
    if isinstance(exc, ProviderError):
        return exc

    if isinstance(exc, TimeoutError):
        return ProviderError(
            code=ProviderErrorCode.TIMEOUT,
            provider_id=provider_id,
            message="Gemini request timed out.",
        )

    if isinstance(exc, ConnectionError):
        return ProviderError(
            code=ProviderErrorCode.CONNECTION_ERROR,
            provider_id=provider_id,
            message="Connection error while reaching Gemini API.",
        )

    if isinstance(exc, genai_errors.APIError):
        status_code = getattr(exc, "code", None)
        status_text = str(getattr(exc, "status", "") or "").upper()
        msg_lower = str(exc).lower()

        if status_code in {401, 403} or status_text in {"UNAUTHENTICATED", "PERMISSION_DENIED"}:
            meta: dict[str, Any] = {"status_code": status_code, "status": status_text}
            if status_code == 401 or status_text == "UNAUTHENTICATED" or "api key" in msg_lower or "api_key" in msg_lower:
                meta["reason"] = "invalid_api_key"
            return ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id=provider_id,
                message="Gemini authentication or permission failed.",
                original_error_metadata=meta,
            )
        if status_code == 429 or status_text == "RESOURCE_EXHAUSTED":
            code = (
                ProviderErrorCode.QUOTA_EXCEEDED
                if "quota" in msg_lower
                else ProviderErrorCode.RATE_LIMITED
            )
            return ProviderError(
                code=code,
                provider_id=provider_id,
                message="Gemini rate limit or quota exceeded.",
                original_error_metadata={"status_code": status_code, "status": status_text},
            )
        if status_code == 404 or status_text == "NOT_FOUND":
            return ProviderError(
                code=ProviderErrorCode.MODEL_UNAVAILABLE,
                provider_id=provider_id,
                message="Configured Gemini model is unavailable.",
                original_error_metadata={"status_code": status_code, "status": status_text},
            )
        if status_code == 400 or status_text == "INVALID_ARGUMENT":
            meta = {"status_code": status_code, "status": status_text}
            if "api key" in msg_lower or "api_key" in msg_lower:
                meta["reason"] = "invalid_api_key"
            return ProviderError(
                code=ProviderErrorCode.INVALID_REQUEST,
                provider_id=provider_id,
                message="Gemini rejected the request as invalid.",
                original_error_metadata=meta,
            )
        if status_code in {408, 504} or status_text == "DEADLINE_EXCEEDED":
            return ProviderError(
                code=ProviderErrorCode.TIMEOUT,
                provider_id=provider_id,
                message="Gemini request deadline exceeded.",
                original_error_metadata={"status_code": status_code, "status": status_text},
            )
        if status_code in {500, 502, 503} or isinstance(exc, genai_errors.ServerError):
            return ProviderError(
                code=ProviderErrorCode.SERVER_ERROR,
                provider_id=provider_id,
                message="Gemini server error.",
                original_error_metadata={"status_code": status_code, "status": status_text},
            )

    return ProviderError(
        code=ProviderErrorCode.UNKNOWN_PROVIDER_ERROR,
        provider_id=provider_id,
        message=f"Unexpected Gemini provider error: {type(exc).__name__}",
    )


class GeminiProvider:
    """Google Gemini implementation of the AIProvider protocol."""

    def __init__(
        self,
        config: GeminiProviderConfig | None = None,
        client_factory: Callable[[str, float], Any] | None = None,
    ) -> None:
        self._config = config or load_gemini_config_from_env()
        self._client_factory = client_factory
        self._last_usage: dict[str, Any] = {}

    @property
    def provider_id(self) -> str:
        return "gemini"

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

        timeout_ms = int(self._config.timeout_seconds * 1000)
        return genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )

    def generate_response(self, request: AIRequest) -> AIResponse:
        """Generate a normalized AIResponse via the Google Gemini API."""
        start = time.perf_counter()
        request_id = f"gemini-{uuid.uuid4().hex[:12]}"

        try:
            client = self._create_client()
            system_instruction = _build_system_instruction(request)
            contents = _build_contents(request)
            gen_config = genai_types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=self._config.temperature,
                max_output_tokens=self._config.max_output_tokens,
            )
            raw = client.models.generate_content(
                model=self._config.model_id,
                contents=contents,
                config=gen_config,
            )
        except Exception as exc:
            mapped = _map_gemini_error(exc, self.provider_id)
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
        text = getattr(raw, "text", None) or ""
        candidates = getattr(raw, "candidates", None) or []
        finish_reason = "stop"
        if candidates:
            raw_reason = getattr(candidates[0], "finish_reason", None)
            if raw_reason is not None:
                finish_reason = str(raw_reason).lower()
                if "safety" in finish_reason:
                    raise ProviderError(
                        code=ProviderErrorCode.CONTENT_FILTERED,
                        provider_id=self.provider_id,
                        message="Gemini response blocked by content safety filter.",
                    )

        usage_meta = getattr(raw, "usage_metadata", None)
        input_tokens = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
        total_tokens = int(getattr(usage_meta, "total_token_count", 0) or (input_tokens + output_tokens))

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
