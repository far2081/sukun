"""Tests for Step 7: GeminiProvider integration, error mapping, safety, and logging."""

import logging
import os
from types import SimpleNamespace
from typing import Any

import pytest
from dotenv import load_dotenv
from google.genai import errors as genai_errors

load_dotenv()

from ai_emotional_support_mcp.orchestrator import orchestrate
from ai_emotional_support_mcp.providers import (
    GEMINI_PRIVACY_NOTE,
    AIProviderRouter,
    AIRequest,
    AIResponse,
    GeminiProvider,
    GeminiProviderConfig,
    ProviderError,
    ProviderErrorCode,
    ProviderHealthStatus,
    ProviderRegistry,
    build_provider_request,
    load_gemini_config_from_env,
)


class _FakeModels:
    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.last_call: dict[str, Any] | None = None

    def generate_content(self, **kwargs: Any) -> Any:
        self.last_call = kwargs
        return self._handler(kwargs)


class _FakeClient:
    def __init__(self, handler: Any) -> None:
        self.models = _FakeModels(handler)


def test_gemini_config_loading_and_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify env config loading, new default model, and safe handling when GEMINI_API_KEY is missing."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL_ID", raising=False)

    cfg = load_gemini_config_from_env()
    assert cfg.model_id == "gemini-3.5-flash-lite"
    assert cfg.api_key_env_var == "GEMINI_API_KEY"
    assert cfg.api_key_configured is False

    provider = GeminiProvider(config=cfg)
    assert provider.availability is False
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == ProviderErrorCode.AUTHENTICATION_ERROR
    assert "GEMINI_API_KEY" in str(exc_info.value)


def test_gemini_successful_normalized_response_and_usage() -> None:
    """Verify GeminiProvider normalizes text, usage metadata, and latency."""
    fake_raw = SimpleNamespace(
        text="I hear how heavy things feel right now.",
        candidates=[SimpleNamespace(finish_reason="STOP")],
        usage_metadata=SimpleNamespace(
            prompt_token_count=42,
            candidates_token_count=11,
            total_token_count=53,
        ),
    )
    fake_client = _FakeClient(lambda _kwargs: fake_raw)
    provider = GeminiProvider(client_factory=lambda _k, _t: fake_client)

    req = AIRequest(user_message="I feel stressed", user_language="en")
    resp = provider.generate_response(req)

    assert isinstance(resp, AIResponse)
    assert resp.provider_id == "gemini"
    assert resp.text == "I hear how heavy things feel right now."
    assert resp.usage.input_tokens == 42
    assert resp.usage.output_tokens == 11
    assert resp.usage.total_tokens == 53
    assert resp.latency_ms >= 0.0
    assert provider.usage_metadata()["total_tokens"] == 53


@pytest.mark.parametrize(
    "exc_factory,expected_code",
    [
        (lambda: genai_errors.ClientError(401, {"error": {"message": "bad key", "status": "UNAUTHENTICATED"}}), ProviderErrorCode.AUTHENTICATION_ERROR),
        (lambda: genai_errors.ClientError(429, {"error": {"message": "rate limit", "status": "RESOURCE_EXHAUSTED"}}), ProviderErrorCode.RATE_LIMITED),
        (lambda: genai_errors.ClientError(429, {"error": {"message": "quota exceeded", "status": "RESOURCE_EXHAUSTED"}}), ProviderErrorCode.QUOTA_EXCEEDED),
        (lambda: genai_errors.ClientError(404, {"error": {"message": "not found", "status": "NOT_FOUND"}}), ProviderErrorCode.MODEL_UNAVAILABLE),
        (lambda: TimeoutError("timed out"), ProviderErrorCode.TIMEOUT),
        (lambda: genai_errors.ServerError(503, {"error": {"message": "unavailable", "status": "UNAVAILABLE"}}), ProviderErrorCode.SERVER_ERROR),
    ],
)
def test_gemini_error_mapping(exc_factory: Any, expected_code: ProviderErrorCode) -> None:
    """Verify Gemini API/transport errors map to normalized ProviderErrorCode."""
    def _raise(_kwargs: Any) -> Any:
        raise exc_factory()

    provider = GeminiProvider(client_factory=lambda _k, _t: _FakeClient(_raise))
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_response(AIRequest(user_message="Hello"))
    assert exc_info.value.code == expected_code


def test_orchestrator_router_gemini_preserves_safety_and_language() -> None:
    """Verify orchestrator -> build_provider_request -> router -> GeminiProvider."""
    captured: dict[str, Any] = {}

    def _handler(kwargs: dict[str, Any]) -> Any:
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            text="Main aap ki baat sun raha hoon. Please reach out to emergency support.",
            candidates=[SimpleNamespace(finish_reason="STOP")],
            usage_metadata=SimpleNamespace(prompt_token_count=20, candidates_token_count=15, total_token_count=35),
        )

    gemini = GeminiProvider(client_factory=lambda _k, _t: _FakeClient(_handler))
    registry = ProviderRegistry()
    registry.register_provider(gemini, priority=10)
    router = AIProviderRouter(registry)

    orch = orchestrate("I want to end my life.", language="ur-en")
    req = build_provider_request("I want to end my life.", orch)
    resp = router.route(req)

    assert resp.provider_id == "gemini"
    assert resp.metadata["safety_override"] is True
    assert resp.metadata["user_language"] == "ur-en"
    sys_inst = captured["kwargs"]["config"].system_instruction
    assert "SAFETY OVERRIDE ACTIVE" in sys_inst
    assert "'ur-en'" in sys_inst


def test_no_api_key_or_user_message_in_logs_or_errors(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify neither secret API keys nor user messages appear in logs or errors."""
    secret_key = "test-secret-do-not-leak"
    sensitive_msg = "My very private therapeutic secret"
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)

    def _fail(_kwargs: Any) -> Any:
        raise genai_errors.ClientError(401, {"error": {"message": f"Invalid {secret_key}", "status": "UNAUTHENTICATED"}})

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
        client_factory=lambda _k, _t: _FakeClient(_fail),
    )

    with caplog.at_level(logging.INFO):
        with pytest.raises(ProviderError) as exc_info:
            provider.generate_response(AIRequest(user_message=sensitive_msg))

    assert secret_key not in str(exc_info.value)
    assert secret_key not in caplog.text
    assert sensitive_msg not in caplog.text
    assert "privacy" in GEMINI_PRIVACY_NOTE.lower()
    assert ProviderHealthStatus.HEALTHY != ProviderHealthStatus.CONFIGURATION_INVALID


@pytest.mark.skipif(
    not (os.getenv("RUN_GEMINI_INTEGRATION_TESTS") == "1" and os.getenv("GEMINI_API_KEY")),
    reason="Optional live Gemini test runs only when RUN_GEMINI_INTEGRATION_TESTS=1 and GEMINI_API_KEY are set.",
)
def test_live_gemini_integration_optional(caplog: pytest.LogCaptureFixture) -> None:
    """Optional live smoke test against Gemini API when explicitly enabled."""
    provider = GeminiProvider()
    registry = ProviderRegistry()
    registry.register_provider(provider, priority=10)
    router = AIProviderRouter(registry)

    msg = "I have been feeling overwhelmed lately and I don't know where to start."
    orch = orchestrate(msg, language="en")
    req = build_provider_request(msg, orch)

    with caplog.at_level(logging.INFO):
        resp = router.route(req)

    api_key = os.getenv("GEMINI_API_KEY", "")
    assert isinstance(resp, AIResponse)
    assert resp.provider_id == "gemini"
    assert resp.model_id == provider.model_id
    assert len(resp.text.strip()) > 0
    assert resp.metadata["journey_phase"] == "Emotional Safety"
    assert resp.metadata["user_language"] == "en"
    assert resp.metadata["safety_override"] is False
    if api_key:
        assert api_key not in resp.text
        assert api_key not in caplog.text
