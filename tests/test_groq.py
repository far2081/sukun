"""Tests for Step 8: GroqProvider integration and Gemini -> Groq failover."""

import logging
import os
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest
from dotenv import load_dotenv
from google.genai import errors as genai_errors

from ai_emotional_support_mcp.orchestrator import orchestrate
from ai_emotional_support_mcp.providers import (
    GROQ_PRIVACY_NOTE,
    AIRequest,
    AIResponse,
    GeminiProvider,
    GroqProvider,
    GroqProviderConfig,
    ProviderError,
    ProviderErrorCode,
    ProviderHealthStatus,
    build_provider_request,
    create_default_router,
    load_groq_config_from_env,
)

load_dotenv()


def _http_request() -> httpx.Request:
    return httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")


def _http_response(status_code: int) -> httpx.Response:
    return httpx.Response(status_code=status_code, request=_http_request())


class _FakeCompletions:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.last_call: dict[str, Any] | None = None

    def create(self, **kwargs: Any) -> Any:
        self.last_call = kwargs
        return self._handler(kwargs)


class _FakeGroqClient:
    def __init__(self, handler: Any) -> None:
        self.chat = SimpleNamespace(completions=_FakeCompletions(handler))


def test_groq_config_loading_and_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Groq env config loading and safe handling when GROQ_API_KEY is missing."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL_ID", raising=False)

    cfg = load_groq_config_from_env()
    assert cfg.model_id == "openai/gpt-oss-120b"
    assert cfg.api_key_env_var == "GROQ_API_KEY"
    assert cfg.api_key_configured is False

    provider = GroqProvider(config=cfg)
    assert provider.availability is False
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == ProviderErrorCode.AUTHENTICATION_ERROR


def test_groq_successful_normalized_response_and_usage() -> None:
    """Verify GroqProvider normalizes text, usage metadata, and latency."""
    fake_raw = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="I am listening and here with you."),
                finish_reason="stop",
            )
        ],
        usage=SimpleNamespace(prompt_tokens=30, completion_tokens=8, total_tokens=38),
    )
    provider = GroqProvider(client_factory=lambda _k, _t: _FakeGroqClient(lambda _kw: fake_raw))

    resp = provider.generate_response(AIRequest(user_message="I feel stressed", user_language="en"))
    assert isinstance(resp, AIResponse)
    assert resp.provider_id == "groq"
    assert resp.model_id == "openai/gpt-oss-120b"
    assert resp.text == "I am listening and here with you."
    assert resp.usage.input_tokens == 30
    assert resp.usage.output_tokens == 8
    assert resp.usage.total_tokens == 38
    assert provider.usage_metadata()["total_tokens"] == 38


@pytest.mark.parametrize(
    "exc_factory,expected_code",
    [
        (lambda: groq.AuthenticationError("bad key", response=_http_response(401), body=None), ProviderErrorCode.AUTHENTICATION_ERROR),
        (lambda: groq.RateLimitError("rate limit", response=_http_response(429), body=None), ProviderErrorCode.RATE_LIMITED),
        (lambda: groq.RateLimitError("quota exceeded", response=_http_response(429), body=None), ProviderErrorCode.QUOTA_EXCEEDED),
        (lambda: groq.NotFoundError("model missing", response=_http_response(404), body=None), ProviderErrorCode.MODEL_UNAVAILABLE),
        (lambda: groq.APITimeoutError(request=_http_request()), ProviderErrorCode.TIMEOUT),
        (lambda: groq.APIConnectionError(request=_http_request()), ProviderErrorCode.CONNECTION_ERROR),
        (lambda: groq.InternalServerError("server err", response=_http_response(500), body=None), ProviderErrorCode.SERVER_ERROR),
        (lambda: groq.BadRequestError("bad req", response=_http_response(400), body=None), ProviderErrorCode.INVALID_REQUEST),
    ],
)
def test_groq_error_mapping(exc_factory: Any, expected_code: ProviderErrorCode) -> None:
    """Verify Groq SDK errors map to normalized ProviderErrorCode."""
    def _raise(_kw: Any) -> Any:
        raise exc_factory()

    provider = GroqProvider(client_factory=lambda _k, _t: _FakeGroqClient(_raise))
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == expected_code


def test_gemini_to_groq_fallback_preserves_full_context() -> None:
    """Verify Gemini (priority 1) -> Groq (priority 2) fallback preserves session, history, and safety."""
    captured_groq: dict[str, Any] = {}

    def _gemini_fail(_kw: Any) -> Any:
        raise genai_errors.ClientError(429, {"error": {"message": "rate limit", "status": "RESOURCE_EXHAUSTED"}})

    def _groq_ok(kw: dict[str, Any]) -> Any:
        captured_groq["kwargs"] = kw
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Fallback response."), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=25, completion_tokens=5, total_tokens=30),
        )

    gemini = GeminiProvider(client_factory=lambda _k, _t: SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: _gemini_fail(kw))))
    groq_prov = GroqProvider(client_factory=lambda _k, _t: _FakeGroqClient(_groq_ok))
    registry, router = create_default_router(gemini_provider=gemini, groq_provider=groq_prov)

    assert [e.provider.provider_id for e in registry.list_providers()] == [
        "gemini",
        "groq",
        "openrouter",
    ]

    orch = orchestrate(
        "I want to end my life.",
        language="ur-en",
        session_context={"session_id": "sess-99"},
        journey_phase="Emotional Safety",
    )
    history = ({"role": "user", "content": "Earlier I felt overwhelmed."},)
    req = build_provider_request("I want to end my life.", orch, conversation_history=history)
    resp = router.route(req)

    assert resp.provider_id == "groq"
    assert resp.metadata["safety_override"] is True
    assert resp.metadata["user_language"] == "ur-en"
    assert resp.metadata["journey_phase"] == "Emotional Safety"
    assert registry.get_health_state("gemini") == ProviderHealthStatus.COOLDOWN

    sent_messages = captured_groq["kwargs"]["messages"]
    assert "SAFETY OVERRIDE ACTIVE" in sent_messages[0]["content"]
    assert sent_messages[1]["content"] == "Earlier I felt overwhelmed."
    assert sent_messages[2]["content"] == "I want to end my life."


def test_gemini_auth_error_does_not_fallback_to_groq() -> None:
    """Verify authentication error on Gemini stops immediately without calling Groq."""
    def _gemini_auth_fail(**_kw: Any) -> Any:
        raise genai_errors.ClientError(401, {"error": {"message": "bad key", "status": "UNAUTHENTICATED"}})

    groq_called = False

    def _groq_handler(_kw: Any) -> Any:
        nonlocal groq_called
        groq_called = True
        return SimpleNamespace(choices=[], usage=None)

    gemini = GeminiProvider(client_factory=lambda _k, _t: SimpleNamespace(models=SimpleNamespace(generate_content=_gemini_auth_fail)))
    groq_prov = GroqProvider(client_factory=lambda _k, _t: _FakeGroqClient(_groq_handler))
    registry, router = create_default_router(gemini_provider=gemini, groq_provider=groq_prov)

    with pytest.raises(ProviderError) as exc_info:
        router.route(AIRequest(user_message="Hello"))

    assert exc_info.value.code == ProviderErrorCode.AUTHENTICATION_ERROR
    assert groq_called is False
    assert registry.get_health_state("gemini") == ProviderHealthStatus.CONFIGURATION_INVALID


def test_no_groq_api_key_or_user_message_in_logs_or_errors(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify neither GROQ_API_KEY nor user messages appear in logs or errors."""
    secret_key = "groq-secret-do-not-leak"
    sensitive_msg = "Private therapeutic disclosure"
    monkeypatch.setenv("GROQ_API_KEY", secret_key)

    def _fail(_kw: Any) -> Any:
        raise groq.AuthenticationError(f"Invalid {secret_key}", response=_http_response(401), body=None)

    provider = GroqProvider(
        config=GroqProviderConfig(
            enabled=True,
            model_id="openai/gpt-oss-120b",
            api_key_env_var="GROQ_API_KEY",
            timeout_seconds=10.0,
            temperature=0.7,
            max_output_tokens=256,
            api_key_configured=True,
        ),
        client_factory=lambda _k, _t: _FakeGroqClient(_fail),
    )

    with caplog.at_level(logging.INFO):
        with pytest.raises(ProviderError) as exc_info:
            provider.generate_response(AIRequest(user_message=sensitive_msg))

    assert secret_key not in str(exc_info.value)
    assert secret_key not in caplog.text
    assert sensitive_msg not in caplog.text
    assert "privacy" in GROQ_PRIVACY_NOTE.lower()


@pytest.mark.skipif(
    not (os.getenv("RUN_GROQ_INTEGRATION_TESTS") == "1" and os.getenv("GROQ_API_KEY")),
    reason="Optional live Groq test runs only when RUN_GROQ_INTEGRATION_TESTS=1 and GROQ_API_KEY are set.",
)
def test_live_groq_integration_optional(caplog: pytest.LogCaptureFixture) -> None:
    """Optional live smoke test against Groq API when explicitly enabled."""
    provider = GroqProvider()
    _, router = create_default_router(
        gemini_provider=GeminiProvider(client_factory=None),
        groq_provider=provider,
    )
    # Route directly through Groq when testing live Groq integration
    from ai_emotional_support_mcp.providers import AIProviderRouter, ProviderRegistry

    reg = ProviderRegistry()
    reg.register_provider(provider, priority=10)
    groq_router = AIProviderRouter(reg)

    msg = "I have been feeling overwhelmed lately and I don't know where to start."
    req = build_provider_request(msg, orchestrate(msg, language="en"))

    with caplog.at_level(logging.INFO):
        resp = groq_router.route(req)

    api_key = os.getenv("GROQ_API_KEY", "")
    assert resp.provider_id == "groq"
    assert len(resp.text.strip()) > 0
    if api_key:
        assert api_key not in resp.text
        assert api_key not in caplog.text
