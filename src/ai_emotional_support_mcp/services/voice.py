"""In-memory Speech-to-Text (STT) service using Groq Whisper."""

import io
import logging
import os
from collections.abc import Callable
from typing import Any

import groq

from ai_emotional_support_mcp.providers.errors import (
    ProviderError,
    ProviderErrorCode,
    classify_error_category,
    format_http_status,
)

logger = logging.getLogger(__name__)

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB


class STTService:
    """Transcribes user speech in-memory without persisting raw audio recordings."""

    def __init__(
        self,
        model_id: str | None = None,
        client_factory: Callable[[str, float], Any] | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._model_id = (
            model_id
            or os.getenv("GROQ_STT_MODEL_ID", "whisper-large-v3-turbo").strip()
            or "whisper-large-v3-turbo"
        )
        self._client_factory = client_factory
        self._timeout_seconds = timeout_seconds

    def _create_client(self) -> Any:
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if self._client_factory is not None:
            return self._client_factory(api_key, self._timeout_seconds)
        if not api_key:
            err = ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id="groq-stt",
                message="GROQ_API_KEY is not configured for speech-to-text.",
                original_error_metadata={"reason": "missing_api_key"},
            )
            logger.warning(
                "stt_failed provider=groq-stt model=%s error_code=%s error_category=%s http_status=%s",
                self._model_id,
                err.code.value,
                classify_error_category(err),
                format_http_status(err),
            )
            raise err
        return groq.Groq(api_key=api_key, timeout=self._timeout_seconds)

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        filename: str = "utterance.webm",
        language: str | None = None,
    ) -> str:
        """Transcribe audio bytes in-memory and return stripped text."""
        if not audio_bytes:
            raise ProviderError(
                code=ProviderErrorCode.INVALID_REQUEST,
                provider_id="groq-stt",
                message="Empty audio recording.",
            )
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise ProviderError(
                code=ProviderErrorCode.INVALID_REQUEST,
                provider_id="groq-stt",
                message="Audio recording exceeds maximum allowed size.",
            )

        client = self._create_client()
        buffer = io.BytesIO(audio_bytes)
        buffer.name = filename or "utterance.webm"

        kwargs: dict[str, Any] = {
            "file": (buffer.name, buffer),
            "model": self._model_id,
        }
        if language in {"en", "ur"}:
            kwargs["language"] = language

        try:
            result = client.audio.transcriptions.create(**kwargs)
        except ProviderError:
            raise
        except Exception as exc:
            mapped = self._map_stt_error(exc)
            logger.warning(
                "stt_failed provider=groq-stt model=%s error_code=%s error_category=%s http_status=%s exception_type=%s",
                self._model_id,
                mapped.code.value,
                classify_error_category(mapped),
                format_http_status(mapped),
                type(exc).__name__,
            )
            raise mapped from exc
        finally:
            buffer.close()

        text = str(getattr(result, "text", "") or "").strip()
        logger.info("stt_succeeded provider=groq-stt model=%s", self._model_id)
        return text

    def _map_stt_error(self, exc: Exception) -> ProviderError:
        """Map Groq SDK / transport exceptions to normalized ProviderError without secrets."""
        status_code = getattr(exc, "status_code", None)
        meta: dict[str, Any] = {"status_code": status_code} if status_code is not None else {}

        if isinstance(exc, (groq.AuthenticationError, groq.PermissionDeniedError)):
            if isinstance(exc, groq.AuthenticationError) or status_code == 401:
                meta["reason"] = "invalid_api_key"
            return ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id="groq-stt",
                message="Speech-to-text authentication failed.",
                original_error_metadata=meta,
            )
        if isinstance(exc, groq.RateLimitError):
            code = (
                ProviderErrorCode.QUOTA_EXCEEDED
                if "quota" in str(exc).lower()
                else ProviderErrorCode.RATE_LIMITED
            )
            return ProviderError(
                code=code,
                provider_id="groq-stt",
                message="Speech-to-text rate limit exceeded.",
                original_error_metadata=meta,
            )
        if isinstance(exc, groq.NotFoundError):
            return ProviderError(
                code=ProviderErrorCode.MODEL_UNAVAILABLE,
                provider_id="groq-stt",
                message="Speech-to-text model unavailable.",
                original_error_metadata=meta,
            )
        if isinstance(exc, (groq.BadRequestError, groq.UnprocessableEntityError)):
            return ProviderError(
                code=ProviderErrorCode.INVALID_REQUEST,
                provider_id="groq-stt",
                message="Invalid audio format or recording.",
                original_error_metadata=meta,
            )
        if isinstance(exc, (groq.APITimeoutError, TimeoutError)):
            return ProviderError(
                code=ProviderErrorCode.TIMEOUT,
                provider_id="groq-stt",
                message="Speech-to-text request timed out.",
                original_error_metadata=meta,
            )
        if isinstance(exc, (groq.APIConnectionError, ConnectionError)):
            return ProviderError(
                code=ProviderErrorCode.CONNECTION_ERROR,
                provider_id="groq-stt",
                message="Connection error while reaching speech-to-text service.",
                original_error_metadata=meta,
            )
        return ProviderError(
            code=ProviderErrorCode.SERVER_ERROR,
            provider_id="groq-stt",
            message="Speech-to-text service unavailable.",
            original_error_metadata=meta,
        )
