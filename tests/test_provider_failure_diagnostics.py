"""Tests for sanitized AI provider failure diagnostics and logging."""

import logging
from pathlib import Path
from typing import Any

import groq
import httpx
import openai
import pytest
from google.genai import errors as genai_errors

from ai_emotional_support_mcp.db import (
    SessionRepository,
    create_db_engine,
    create_session_factory,
    init_db,
    session_scope,
)
from ai_emotional_support_mcp.providers import (
    AIProviderRouter,
    AIRequest,
    GeminiProvider,
    GroqProvider,
    MockAIProvider,
    OpenRouterProvider,
    ProviderError,
    ProviderErrorCode,
    ProviderRegistry,
)
from ai_emotional_support_mcp.providers.config import (
    GeminiProviderConfig,
    GroqProviderConfig,
    OpenRouterProviderConfig,
)
from ai_emotional_support_mcp.providers.errors import (
    classify_error_category,
    format_http_status,
)
from ai_emotional_support_mcp.services import ConversationService


def _make_request(user_message: str = "My private user message should never be logged") -> AIRequest:
    return AIRequest(
        user_message=user_message,
        session_id="sess-diag-1",
        user_language="en",
        journey_phase="phase_1",
        system_instructions="Be warm and concise.",
    )


def _make_factory(tmp_path: Path) -> Any:
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'diag.db').as_posix()}")
    init_db(engine)
    return create_session_factory(engine)


@pytest.mark.parametrize(
    ("error", "expected_category", "expected_status"),
    [
        (
            ProviderError(
                ProviderErrorCode.AUTHENTICATION_ERROR,
                "gemini",
                original_error_metadata={"reason": "missing_api_key"},
            ),
            "missing_api_key",
            "none",
        ),
        (
            ProviderError(
                ProviderErrorCode.AUTHENTICATION_ERROR,
                "groq",
                original_error_metadata={"status_code": 401},
            ),
            "invalid_api_key",
            "401",
        ),
        (
            ProviderError(
                ProviderErrorCode.INVALID_REQUEST,
                "gemini",
                original_error_metadata={"status_code": 400, "reason": "invalid_api_key"},
            ),
            "invalid_api_key",
            "400",
        ),
        (
            ProviderError(
                ProviderErrorCode.AUTHENTICATION_ERROR,
                "openrouter",
                original_error_metadata={"status_code": 403},
            ),
            "authentication_error",
            "403",
        ),
        (
            ProviderError(
                ProviderErrorCode.QUOTA_EXCEEDED,
                "gemini",
                original_error_metadata={"status_code": 429},
            ),
            "quota_exceeded",
            "429",
        ),
        (
            ProviderError(
                ProviderErrorCode.RATE_LIMITED,
                "groq",
                original_error_metadata={"status_code": 429},
            ),
            "rate_limit",
            "429",
        ),
        (
            ProviderError(ProviderErrorCode.TIMEOUT, "openrouter"),
            "timeout",
            "none",
        ),
        (
            ProviderError(ProviderErrorCode.CONNECTION_ERROR, "gemini"),
            "network_error",
            "none",
        ),
        (
            ProviderError(
                ProviderErrorCode.MODEL_UNAVAILABLE,
                "groq",
                original_error_metadata={"status_code": 404},
            ),
            "model_error",
            "404",
        ),
        (
            ProviderError(
                ProviderErrorCode.SERVER_ERROR,
                "openrouter",
                original_error_metadata={"status_code": 503},
            ),
            "server_error",
            "503",
        ),
        (
            ProviderError(ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, "gemini"),
            "provider_error",
            "none",
        ),
    ],
)
def test_classify_error_category_and_http_status(
    error: ProviderError, expected_category: str, expected_status: str
) -> None:
    """Verify normalized error category and HTTP status formatting."""
    assert classify_error_category(error) == expected_category
    assert format_http_status(error) == expected_status


def test_gemini_logs_sanitized_failure_without_secrets(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Gemini provider logs provider_id, error_category, http_status without secrets."""
    secret_key = "AIzaSecretTestKey999"
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)

    class FailingGeminiModels:
        def generate_content(self, **_kwargs: Any) -> Any:
            raise genai_errors.APIError(
                400,
                {
                    "error": {
                        "code": 400,
                        "status": "INVALID_ARGUMENT",
                        "message": f"API key not valid: {secret_key}",
                    }
                },
            )

    class FakeClient:
        models = FailingGeminiModels()

    provider = GeminiProvider(
        config=GeminiProviderConfig(
            enabled=True,
            model_id="gemini-3.5-flash-lite",
            api_key_env_var="GEMINI_API_KEY",
            timeout_seconds=10.0,
            temperature=0.7,
            max_output_tokens=256,
            api_key_configured=True,
        ),
        client_factory=lambda _key, _timeout: FakeClient(),
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError):
            provider.generate_response(_make_request("User secret message 123"))

    assert "provider_request_failed" in caplog.text
    assert "provider_id=gemini" in caplog.text
    assert "error_category=invalid_api_key" in caplog.text
    assert "http_status=400" in caplog.text
    assert secret_key not in caplog.text
    assert "User secret message 123" not in caplog.text


def test_groq_and_openrouter_log_sanitized_401_without_secrets(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Groq and OpenRouter log 401 invalid_api_key without leaking keys or user text."""
    groq_secret = "gsk_super_secret_token_abc"
    or_secret = "sk-or-v1-super-secret-token-xyz"
    monkeypatch.setenv("GROQ_API_KEY", groq_secret)
    monkeypatch.setenv("OPENROUTER_API_KEY", or_secret)

    req = httpx.Request("POST", "https://api.example.com/v1/chat/completions")
    resp_401 = httpx.Response(401, request=req)

    class FailingGroqCompletions:
        def create(self, **_kwargs: Any) -> Any:
            raise groq.AuthenticationError(
                f"Invalid API Key: {groq_secret}",
                response=resp_401,
                body=None,
            )

    class FakeGroqClient:
        chat = type("Chat", (), {"completions": FailingGroqCompletions()})()

    groq_provider = GroqProvider(
        config=GroqProviderConfig(
            enabled=True,
            model_id="openai/gpt-oss-120b",
            api_key_env_var="GROQ_API_KEY",
            timeout_seconds=10.0,
            temperature=0.7,
            max_output_tokens=256,
            api_key_configured=True,
        ),
        client_factory=lambda _key, _timeout: FakeGroqClient(),
    )

    class FailingOpenAICompletions:
        def create(self, **_kwargs: Any) -> Any:
            raise openai.AuthenticationError(
                f"Bearer {or_secret} rejected",
                response=resp_401,
                body=None,
            )

    class FakeOpenAIClient:
        chat = type("Chat", (), {"completions": FailingOpenAICompletions()})()

    openrouter_provider = OpenRouterProvider(
        config=OpenRouterProviderConfig(
            enabled=True,
            model_id="google/gemini-3.5-flash-lite",
            api_key_env_var="OPENROUTER_API_KEY",
            base_url="https://openrouter.ai/api/v1",
            timeout_seconds=10.0,
            temperature=0.7,
            max_output_tokens=256,
            require_zdr=False,
            data_collection="deny",
            api_key_configured=True,
        ),
        client_factory=lambda _key, _base, _timeout: FakeOpenAIClient(),
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError):
            groq_provider.generate_response(_make_request("Sensitive groq msg"))
        with pytest.raises(ProviderError):
            openrouter_provider.generate_response(_make_request("Sensitive openrouter msg"))

    assert "provider_id=groq" in caplog.text
    assert "provider_id=openrouter" in caplog.text
    assert "error_category=invalid_api_key" in caplog.text
    assert "http_status=401" in caplog.text
    assert groq_secret not in caplog.text
    assert or_secret not in caplog.text
    assert "Sensitive groq msg" not in caplog.text
    assert "Sensitive openrouter msg" not in caplog.text


def test_router_preserves_fallback_order_and_logs_each_failure(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify router logs each provider failure and preserves priority fallback order."""

    class _StatusFailingProvider(MockAIProvider):
        def __init__(self, provider_id: str, error: ProviderError) -> None:
            super().__init__(provider_id=provider_id)
            self._error = error

        def generate_response(self, request: AIRequest) -> Any:
            raise self._error

    registry = ProviderRegistry()
    registry.register_provider(
        _StatusFailingProvider(
            provider_id="gemini",
            error=ProviderError(
                ProviderErrorCode.RATE_LIMITED,
                "gemini",
                original_error_metadata={"status_code": 429},
            ),
        ),
        priority=10,
    )
    registry.register_provider(
        MockAIProvider(provider_id="groq", scenario="timeout"),
        priority=20,
    )
    registry.register_provider(
        MockAIProvider(provider_id="openrouter", scenario="success"),
        priority=30,
    )

    router = AIProviderRouter(registry)
    with caplog.at_level(logging.WARNING):
        result = router.route(_make_request())

    assert result.provider_id == "openrouter"
    assert (
        "router_provider_failed provider_id=gemini error_code=RATE_LIMITED "
        "error_category=rate_limit http_status=429 fallback_allowed=True"
    ) in caplog.text
    assert (
        "router_provider_failed provider_id=groq error_code=TIMEOUT "
        "error_category=timeout http_status=none fallback_allowed=True"
    ) in caplog.text


def test_router_logs_states_when_no_compatible_providers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify router logs sanitized provider states when no compatible providers are available."""
    registry = ProviderRegistry()
    registry.register_provider(MockAIProvider(provider_id="gemini", available=False), priority=10)
    registry.register_provider(MockAIProvider(provider_id="groq", available=False), priority=20)
    router = AIProviderRouter(registry)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError) as exc_info:
            router.route(_make_request())

    assert exc_info.value.code == ProviderErrorCode.MODEL_UNAVAILABLE
    assert "router_no_compatible_providers" in caplog.text
    assert "gemini:HEALTHY:configured=False" in caplog.text
    assert "groq:HEALTHY:configured=False" in caplog.text


def test_conversation_service_logs_sanitized_provider_and_unexpected_errors(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify ConversationService logs provider_id, error_category, http_status without user text or secrets."""
    factory = _make_factory(tmp_path)
    session_id = "sess-conv-diag-1"

    class _AuthFailingProvider(MockAIProvider):
        def generate_response(self, request: AIRequest) -> Any:
            raise ProviderError(
                ProviderErrorCode.AUTHENTICATION_ERROR,
                "groq",
                message="Secret Bearer eyJhbGciOiJIUzI1NiJ9 should never log",
                original_error_metadata={"status_code": 401, "reason": "invalid_api_key"},
            )

    registry = ProviderRegistry()
    registry.register_provider(_AuthFailingProvider(provider_id="groq"), priority=10)
    service = ConversationService(session_factory=factory, router=AIProviderRouter(registry))

    with caplog.at_level(logging.WARNING):
        res = service.send_message("user-diag-1", session_id, "My personal distress message")

    assert res["status"] == "provider_unavailable"
    assert (
        f"conversation_provider_failed session_id={session_id} provider_id=groq "
        "error_code=AUTHENTICATION_ERROR error_category=invalid_api_key http_status=401"
    ) in caplog.text
    assert "eyJhbGciOiJIUzI1NiJ9" not in caplog.text
    assert "My personal distress message" not in caplog.text

    # Also verify unexpected exceptions log only exception_type, never str(exc)
    caplog.clear()

    class ExplodingRouter:
        def route(self, _request: AIRequest) -> Any:
            raise RuntimeError("Bearer sk-secret-unexpected-leak")

    exploding_service = ConversationService(
        session_factory=factory,
        router=ExplodingRouter(),  # type: ignore[arg-type]
    )
    with caplog.at_level(logging.WARNING):
        res2 = exploding_service.send_message("user-diag-1", session_id, "Another private message")

    assert res2["status"] == "provider_unavailable"
    assert f"conversation_provider_unexpected_error session_id={session_id} exception_type=RuntimeError" in caplog.text
    assert "sk-secret-unexpected-leak" not in caplog.text
    assert "Another private message" not in caplog.text
