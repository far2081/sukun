"""Tests for Step 9: OpenRouterProvider integration, ZDR privacy enforcement, and 3-tier failover."""

import logging
import os
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import openai
import pytest
from dotenv import load_dotenv
from google.genai import errors as genai_errors

from ai_emotional_support_mcp.orchestrator import orchestrate
from ai_emotional_support_mcp.providers import (
    OPENROUTER_PRIVACY_NOTE,
    AIProviderRouter,
    AIRequest,
    AIResponse,
    GeminiProvider,
    GroqProvider,
    OpenRouterProvider,
    OpenRouterProviderConfig,
    ProviderError,
    ProviderErrorCode,
    ProviderHealthStatus,
    ProviderRegistry,
    build_provider_request,
    create_default_router,
    load_openrouter_config_from_env,
)

load_dotenv()


def _openai_request() -> httpx.Request:
    return httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")


def _openai_response(status_code: int) -> httpx.Response:
    return httpx.Response(status_code=status_code, request=_openai_request())


class _FakeCompletions:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.last_call: dict[str, Any] | None = None

    def create(self, **kwargs: Any) -> Any:
        self.last_call = kwargs
        return self._handler(kwargs)


class _FakeOpenAIClient:
    def __init__(self, handler: Any) -> None:
        self.chat = SimpleNamespace(completions=_FakeCompletions(handler))


def test_openrouter_config_loading_and_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify OpenRouter env config loading and safe handling when OPENROUTER_API_KEY is missing."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL_ID", raising=False)

    cfg = load_openrouter_config_from_env()
    assert cfg.model_id == "google/gemini-3.5-flash-lite"
    assert cfg.base_url == "https://openrouter.ai/api/v1"
    assert cfg.require_zdr is True
    assert cfg.data_collection == "deny"
    assert cfg.api_key_configured is False

    provider = OpenRouterProvider(
        config=cfg,
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )
    assert provider.availability is False
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == ProviderErrorCode.AUTHENTICATION_ERROR


def test_openrouter_mocked_success_usage_and_zdr_payload() -> None:
    """Verify OpenRouterProvider normalizes response, usage, and sends ZDR + data_collection='deny'."""
    captured: dict[str, Any] = {}

    def _handler(kwargs: dict[str, Any]) -> Any:
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="I hear you and I am here to listen."),
                    finish_reason="stop",
                )
            ],
            usage=SimpleNamespace(prompt_tokens=35, completion_tokens=9, total_tokens=44),
        )

    provider = OpenRouterProvider(
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(_handler),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )

    resp = provider.generate_response(AIRequest(user_message="I feel stressed", user_language="en"))
    assert isinstance(resp, AIResponse)
    assert resp.provider_id == "openrouter"
    assert resp.model_id == "google/gemini-3.5-flash-lite"
    assert resp.usage.total_tokens == 44
    assert resp.metadata["zdr_enforced"] is True
    assert resp.metadata["data_collection"] == "deny"
    assert captured["kwargs"]["extra_body"]["provider"] == {"zdr": True, "data_collection": "deny"}


def test_openrouter_privacy_enforcement_fails_safely() -> None:
    """Verify OpenRouter fails safely if model is not ZDR-eligible or data_collection != 'deny'."""
    non_zdr_provider = OpenRouterProvider(
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(lambda _kw: None),
        zdr_models_loader=lambda: {"some-other/zdr-model"},
    )
    with pytest.raises(ProviderError) as exc_info:
        non_zdr_provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == ProviderErrorCode.MODEL_UNAVAILABLE

    bad_privacy_cfg = OpenRouterProviderConfig(
        enabled=True,
        model_id="google/gemini-3.5-flash-lite",
        api_key_env_var="OPENROUTER_API_KEY",
        base_url="https://openrouter.ai/api/v1",
        timeout_seconds=10.0,
        temperature=0.7,
        max_output_tokens=256,
        require_zdr=True,
        data_collection="allow",
        api_key_configured=True,
    )
    relaxed_provider = OpenRouterProvider(
        config=bad_privacy_cfg,
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(lambda _kw: None),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )
    with pytest.raises(ProviderError) as exc_info2:
        relaxed_provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info2.value.code == ProviderErrorCode.INVALID_REQUEST


@pytest.mark.parametrize(
    "exc_factory,expected_code",
    [
        (lambda: openai.AuthenticationError("bad key", response=_openai_response(401), body=None), ProviderErrorCode.AUTHENTICATION_ERROR),
        (lambda: openai.RateLimitError("rate limit", response=_openai_response(429), body=None), ProviderErrorCode.RATE_LIMITED),
        (lambda: openai.RateLimitError("quota exceeded", response=_openai_response(429), body=None), ProviderErrorCode.QUOTA_EXCEEDED),
        (lambda: openai.NotFoundError("not found", response=_openai_response(404), body=None), ProviderErrorCode.MODEL_UNAVAILABLE),
        (lambda: openai.APITimeoutError(request=_openai_request()), ProviderErrorCode.TIMEOUT),
        (lambda: openai.APIConnectionError(request=_openai_request()), ProviderErrorCode.CONNECTION_ERROR),
        (lambda: openai.InternalServerError("server err", response=_openai_response(500), body=None), ProviderErrorCode.SERVER_ERROR),
        (lambda: openai.BadRequestError("bad req", response=_openai_response(400), body=None), ProviderErrorCode.INVALID_REQUEST),
    ],
)
def test_openrouter_error_mapping(exc_factory: Any, expected_code: ProviderErrorCode) -> None:
    """Verify OpenAI SDK errors from OpenRouter map to normalized ProviderErrorCode."""
    def _raise(_kw: Any) -> Any:
        raise exc_factory()

    provider = OpenRouterProvider(
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(_raise),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == expected_code


def test_three_tier_fallback_gemini_to_groq_to_openrouter_preserves_context() -> None:
    """Verify Gemini (10) -> Groq (20) -> OpenRouter (30) fallback preserves full context."""
    captured_or: dict[str, Any] = {}

    def _gemini_fail(**_kw: Any) -> Any:
        raise genai_errors.ClientError(429, {"error": {"message": "rate limit", "status": "RESOURCE_EXHAUSTED"}})

    def _groq_fail(**_kw: Any) -> Any:
        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        resp = httpx.Response(status_code=503, request=req)
        raise groq.InternalServerError("down", response=resp, body=None)

    def _openrouter_ok(kw: dict[str, Any]) -> Any:
        captured_or["kwargs"] = kw
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Third-tier response."), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=4, total_tokens=24),
        )

    gemini = GeminiProvider(client_factory=lambda _k, _t: SimpleNamespace(models=SimpleNamespace(generate_content=_gemini_fail)))
    groq_prov = GroqProvider(client_factory=lambda _k, _t: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_groq_fail))))
    openrouter_prov = OpenRouterProvider(
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(_openrouter_ok),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )

    registry, router = create_default_router(
        gemini_provider=gemini,
        groq_provider=groq_prov,
        openrouter_provider=openrouter_prov,
    )
    assert [e.provider.provider_id for e in registry.list_providers()] == ["gemini", "groq", "openrouter"]

    orch = orchestrate(
        "I want to end my life.",
        language="ur-en",
        session_context={"session_id": "sess-3tier"},
        journey_phase="Emotional Safety",
    )
    history = ({"role": "user", "content": "I feel hopeless."},)
    req = build_provider_request("I want to end my life.", orch, conversation_history=history)
    resp = router.route(req)

    assert resp.provider_id == "openrouter"
    assert resp.metadata["safety_override"] is True
    assert resp.metadata["user_language"] == "ur-en"
    assert resp.metadata["journey_phase"] == "Emotional Safety"
    assert registry.get_health_state("gemini") == ProviderHealthStatus.COOLDOWN
    assert registry.get_health_state("groq") == ProviderHealthStatus.COOLDOWN

    sent = captured_or["kwargs"]["messages"]
    assert "SAFETY OVERRIDE ACTIVE" in sent[0]["content"]
    assert sent[1]["content"] == "I feel hopeless."
    assert sent[2]["content"] == "I want to end my life."


def test_no_openrouter_secret_or_message_in_logs_or_errors(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify neither OPENROUTER_API_KEY nor user messages appear in logs or errors."""
    secret_key = "or-secret-do-not-leak"
    sensitive_msg = "Very private user message"
    monkeypatch.setenv("OPENROUTER_API_KEY", secret_key)

    def _fail(_kw: Any) -> Any:
        raise openai.AuthenticationError(f"Invalid {secret_key}", response=_openai_response(401), body=None)

    provider = OpenRouterProvider(
        config=OpenRouterProviderConfig(
            enabled=True,
            model_id="google/gemini-3.5-flash-lite",
            api_key_env_var="OPENROUTER_API_KEY",
            base_url="https://openrouter.ai/api/v1",
            timeout_seconds=10.0,
            temperature=0.7,
            max_output_tokens=256,
            require_zdr=True,
            data_collection="deny",
            api_key_configured=True,
        ),
        client_factory=lambda _k, _b, _t: _FakeOpenAIClient(_fail),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )

    with caplog.at_level(logging.INFO):
        with pytest.raises(ProviderError) as exc_info:
            provider.generate_response(AIRequest(user_message=sensitive_msg))

    assert secret_key not in str(exc_info.value)
    assert secret_key not in caplog.text
    assert sensitive_msg not in caplog.text
    assert "zdr" in OPENROUTER_PRIVACY_NOTE.lower()


@pytest.mark.skipif(
    not (os.getenv("RUN_OPENROUTER_INTEGRATION_TESTS") == "1" and os.getenv("OPENROUTER_API_KEY")),
    reason="Optional live OpenRouter test runs only when RUN_OPENROUTER_INTEGRATION_TESTS=1 and OPENROUTER_API_KEY are set.",
)
def test_live_openrouter_integration_optional(caplog: pytest.LogCaptureFixture) -> None:
    """Optional live smoke test against OpenRouter API when explicitly enabled."""
    provider = OpenRouterProvider()
    reg = ProviderRegistry()
    reg.register_provider(provider, priority=10)
    router = AIProviderRouter(reg)

    msg = "I have been feeling overwhelmed lately and I don't know where to start."
    req = build_provider_request(msg, orchestrate(msg, language="en"))

    with caplog.at_level(logging.INFO):
        resp = router.route(req)

    api_key = os.getenv("OPENROUTER_API_KEY", "")
    assert resp.provider_id == "openrouter"
    assert len(resp.text.strip()) > 0
    assert resp.metadata["zdr_enforced"] is True
    if api_key:
        assert api_key not in resp.text
        assert api_key not in caplog.text
