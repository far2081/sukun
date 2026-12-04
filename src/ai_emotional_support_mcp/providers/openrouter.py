"""OpenRouter provider adapter using the official OpenAI SDK with ZDR privacy enforcement."""

import logging
import os
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx
import openai

from ai_emotional_support_mcp.providers.config import (
    OpenRouterProviderConfig,
    load_openrouter_config_from_env,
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

OPENROUTER_PRIVACY_NOTE: str = (
    "OpenRouter Provider Privacy Notice:\n"
    "- Data sent: structured therapeutic context, system instructions, conversation history, "
    "and the user's message.\n"
    "- Privacy enforcement: requires Zero Data Retention (zdr=True) and data_collection='deny' "
    "by default; fails safely if the configured model does not satisfy ZDR.\n"
    "- Production requirement: OpenRouter and underlying model provider privacy terms must be "
    "reviewed and the production privacy policy finalized before launch."
)


def fetch_zdr_model_ids(base_url: str = "https://openrouter.ai/api/v1", timeout: float = 10.0) -> set[str]:
    """Query OpenRouter's official ZDR endpoints list and return eligible model IDs."""
    url = f"{base_url.rstrip('/')}/endpoints/zdr"
    resp = httpx.get(url, timeout=timeout)
    resp.raise_for_status()
    data = resp.json().get("data", [])
    return {str(item.get("model_id")) for item in data if item.get("model_id")}


def _build_messages(request: AIRequest) -> list[dict[str, str]]:
    """Build OpenAI-compatible chat messages for OpenRouter."""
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


def _map_openrouter_error(exc: Exception, provider_id: str) -> ProviderError:
    """Map openai SDK and transport exceptions to normalized ProviderError."""
    if isinstance(exc, ProviderError):
        return exc

    status_code = getattr(exc, "status_code", None)

    if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
        meta: dict[str, Any] = {"status_code": status_code}
        if isinstance(exc, openai.AuthenticationError) or status_code == 401:
            meta["reason"] = "invalid_api_key"
        return ProviderError(
            code=ProviderErrorCode.AUTHENTICATION_ERROR,
            provider_id=provider_id,
            message="OpenRouter authentication or permission failed.",
            original_error_metadata=meta,
        )

    if isinstance(exc, openai.RateLimitError):
        msg_lower = str(exc).lower()
        code = (
            ProviderErrorCode.QUOTA_EXCEEDED
            if "quota" in msg_lower
            else ProviderErrorCode.RATE_LIMITED
        )
        return ProviderError(
            code=code,
            provider_id=provider_id,
            message="OpenRouter rate limit or quota exceeded.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, openai.NotFoundError):
        return ProviderError(
            code=ProviderErrorCode.MODEL_UNAVAILABLE,
            provider_id=provider_id,
            message="Configured OpenRouter model is unavailable.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, (openai.BadRequestError, openai.UnprocessableEntityError)):
        return ProviderError(
            code=ProviderErrorCode.INVALID_REQUEST,
            provider_id=provider_id,
            message="OpenRouter rejected the request as invalid.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, (openai.APITimeoutError, TimeoutError)):
        return ProviderError(
            code=ProviderErrorCode.TIMEOUT,
            provider_id=provider_id,
            message="OpenRouter request timed out.",
        )

    if isinstance(exc, (openai.APIConnectionError, ConnectionError)):
        return ProviderError(
            code=ProviderErrorCode.CONNECTION_ERROR,
            provider_id=provider_id,
            message="Connection error while reaching OpenRouter API.",
        )

    if isinstance(exc, openai.InternalServerError):
        return ProviderError(
            code=ProviderErrorCode.SERVER_ERROR,
            provider_id=provider_id,
            message="OpenRouter server error.",
            original_error_metadata={"status_code": status_code},
        )

    if isinstance(exc, openai.APIStatusError):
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
            message="OpenRouter API status error.",
            original_error_metadata={"status_code": status_code},
        )

    return ProviderError(
        code=ProviderErrorCode.UNKNOWN_PROVIDER_ERROR,
        provider_id=provider_id,
        message=f"Unexpected OpenRouter provider error: {type(exc).__name__}",
    )


class OpenRouterProvider:
    """OpenRouter implementation of the AIProvider protocol."""

    def __init__(
        self,
        config: OpenRouterProviderConfig | None = None,
        client_factory: Callable[[str, str, float], Any] | None = None,
        zdr_models_loader: Callable[[], set[str]] | None = None,
    ) -> None:
        self._config = config or load_openrouter_config_from_env()
        self._client_factory = client_factory
        self._zdr_models_loader = zdr_models_loader
        self._zdr_cache: set[str] | None = None
        self._last_usage: dict[str, Any] = {}

    @property
    def provider_id(self) -> str:
        return "openrouter"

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

    def _enforce_privacy_policy(self) -> None:
        """Verify ZDR and data_collection='deny' without silently relaxing privacy."""
        if self._config.require_zdr and self._config.data_collection != "deny":
            raise ProviderError(
                code=ProviderErrorCode.INVALID_REQUEST,
                provider_id=self.provider_id,
                message="OpenRouter privacy policy requires data_collection='deny' when require_zdr=True.",
            )

        if not self._config.require_zdr:
            return

        if self._zdr_cache is None:
            try:
                loader = self._zdr_models_loader or (
                    lambda: fetch_zdr_model_ids(
                        base_url=self._config.base_url,
                        timeout=min(self._config.timeout_seconds, 10.0),
                    )
                )
                self._zdr_cache = loader()
            except Exception as exc:
                raise ProviderError(
                    code=ProviderErrorCode.MODEL_UNAVAILABLE,
                    provider_id=self.provider_id,
                    message="Unable to verify OpenRouter ZDR eligibility; failing safely.",
                ) from exc

        if self._config.model_id not in self._zdr_cache:
            raise ProviderError(
                code=ProviderErrorCode.MODEL_UNAVAILABLE,
                provider_id=self.provider_id,
                message=f"Model '{self._config.model_id}' does not satisfy ZDR privacy policy.",
            )

    def _create_client(self) -> Any:
        api_key = os.getenv(self._config.api_key_env_var, "").strip()
        if self._client_factory is not None:
            return self._client_factory(api_key, self._config.base_url, self._config.timeout_seconds)

        if not api_key:
            raise ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id=self.provider_id,
                message=f"Environment variable '{self._config.api_key_env_var}' is not set.",
                original_error_metadata={"reason": "missing_api_key"},
            )

        return openai.OpenAI(
            api_key=api_key,
            base_url=self._config.base_url,
            timeout=self._config.timeout_seconds,
        )

    def generate_response(self, request: AIRequest) -> AIResponse:
        """Generate a normalized AIResponse via OpenRouter with ZDR privacy enforcement."""
        start = time.perf_counter()
        request_id = f"openrouter-{uuid.uuid4().hex[:12]}"

        try:
            self._enforce_privacy_policy()
            client = self._create_client()
            messages = _build_messages(request)
            extra_body: dict[str, Any] = {
                "provider": {
                    "zdr": self._config.require_zdr,
                    "data_collection": self._config.data_collection,
                }
            }
            raw = client.chat.completions.create(
                model=self._config.model_id,
                messages=messages,
                temperature=self._config.temperature,
                max_tokens=self._config.max_output_tokens,
                extra_body=extra_body,
            )
        except Exception as exc:
            mapped = _map_openrouter_error(exc, self.provider_id)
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
                        message="OpenRouter response blocked by content filter.",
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
            "zdr": self._config.require_zdr,
            "data_collection": self._config.data_collection,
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
                "zdr_enforced": self._config.require_zdr,
                "data_collection": self._config.data_collection,
            },
        )

    def health_check(self) -> bool:
        return self.availability

    def usage_metadata(self) -> dict[str, Any]:
        return dict(self._last_usage)
