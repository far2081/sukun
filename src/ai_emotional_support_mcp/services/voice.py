"""In-memory Speech-to-Text (STT) service using Groq Whisper."""

import io
import logging
import os
from collections.abc import Callable
from typing import Any

import groq

from ai_emotional_support_mcp.providers.errors import ProviderError, ProviderErrorCode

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
            raise ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id="groq-stt",
                message="GROQ_API_KEY is not configured for speech-to-text.",
            )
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
        except (groq.AuthenticationError, groq.PermissionDeniedError) as exc:
            logger.warning("stt_auth_failed provider=groq-stt")
            raise ProviderError(
                code=ProviderErrorCode.AUTHENTICATION_ERROR,
                provider_id="groq-stt",
                message="Speech-to-text authentication failed.",
            ) from exc
        except groq.RateLimitError as exc:
            logger.warning("stt_rate_limited provider=groq-stt")
            raise ProviderError(
                code=ProviderErrorCode.RATE_LIMITED,
                provider_id="groq-stt",
                message="Speech-to-text rate limit exceeded.",
            ) from exc
        except (groq.APITimeoutError, TimeoutError) as exc:
            logger.warning("stt_timeout provider=groq-stt")
            raise ProviderError(
                code=ProviderErrorCode.TIMEOUT,
                provider_id="groq-stt",
                message="Speech-to-text request timed out.",
            ) from exc
        except Exception as exc:
            logger.warning("stt_failed provider=groq-stt error=%s", type(exc).__name__)
            raise ProviderError(
                code=ProviderErrorCode.SERVER_ERROR,
                provider_id="groq-stt",
                message="Speech-to-text service unavailable.",
            ) from exc
        finally:
            buffer.close()

        text = str(getattr(result, "text", "") or "").strip()
        logger.info("stt_succeeded provider=groq-stt model=%s", self._model_id)
        return text
