"""Tests for Step 6: AI Provider Abstraction & Failover Router."""

import pytest

from ai_emotional_support_mcp.orchestrator import orchestrate
from ai_emotional_support_mcp.providers import (
    PRIVACY_BOUNDARY_NOTES,
    AIProviderRouter,
    AIRequest,
    AIResponse,
    CloudflareProvider,
    GeminiProvider,
    GroqProvider,
    MockAIProvider,
    OpenRouterProvider,
    ProviderCapability,
    ProviderError,
    ProviderErrorCode,
    ProviderHealthStatus,
    ProviderRegistry,
    build_provider_request,
    load_provider_config_from_env,
)


def test_provider_registration_priority_and_capabilities() -> None:
    """Verify registry registration, priority ordering, enable/disable, and capability filtering."""
    registry = ProviderRegistry()
    p_low = MockAIProvider(provider_id="p-low", model_id="m1")
    p_high = MockAIProvider(
        provider_id="p-high",
        model_id="m2",
        capabilities=frozenset({ProviderCapability.TEXT_GENERATION, ProviderCapability.STREAMING_TEXT}),
    )
    registry.register_provider(p_low, priority=30)
    registry.register_provider(p_high, priority=10)

    ordered = [e.provider.provider_id for e in registry.list_providers()]
    assert ordered == ["p-high", "p-low"]

    streaming = registry.get_compatible_providers((ProviderCapability.STREAMING_TEXT,))
    assert [p.provider_id for p in streaming] == ["p-high"]

    registry.disable_provider("p-high")
    assert registry.get_health_state("p-high") == ProviderHealthStatus.DISABLED
    assert [p.provider_id for p in registry.get_compatible_providers()] == ["p-low"]

    registry.enable_provider("p-high")
    assert registry.get_health_state("p-high") == ProviderHealthStatus.HEALTHY
    assert registry.remove_provider("p-low") is True


def test_successful_provider_response_and_usage_metadata() -> None:
    """Verify normalized AIResponse and AIUsage from MockAIProvider."""
    registry = ProviderRegistry()
    mock = MockAIProvider(provider_id="primary", model_id="mock-1")
    registry.register_provider(mock, priority=10)
    router = AIProviderRouter(registry)

    resp = router.route(AIRequest(user_message="Hello there", user_language="en"))
    assert isinstance(resp, AIResponse)
    assert resp.provider_id == "primary"
    assert resp.model_id == "mock-1"
    assert resp.usage.total_tokens > 0
    assert resp.usage.provider_id == "primary"
    assert mock.usage_metadata()["call_count"] == 1


@pytest.mark.parametrize(
    "scenario,expected_code",
    [
        ("rate_limited", ProviderErrorCode.RATE_LIMITED),
        ("quota_exceeded", ProviderErrorCode.QUOTA_EXCEEDED),
        ("timeout", ProviderErrorCode.TIMEOUT),
        ("server_error", ProviderErrorCode.SERVER_ERROR),
        ("model_unavailable", ProviderErrorCode.MODEL_UNAVAILABLE),
    ],
)
def test_automatic_fallback_on_transient_errors(
    scenario: str,
    expected_code: ProviderErrorCode,
) -> None:
    """Verify router falls back to next provider and marks failed provider in cooldown."""
    registry = ProviderRegistry()
    failing = MockAIProvider(provider_id="failing", scenario=scenario)
    backup = MockAIProvider(provider_id="backup", scenario="success")
    registry.register_provider(failing, priority=10)
    registry.register_provider(backup, priority=20)

    router = AIProviderRouter(registry, default_cooldown_seconds=30.0)
    resp = router.route(AIRequest(user_message="Need support"))

    assert resp.provider_id == "backup"
    assert failing.call_count == 1
    assert backup.call_count == 1
    assert registry.get_health_state("failing") == ProviderHealthStatus.COOLDOWN
    assert registry.list_providers()[0].last_error_code == expected_code


def test_authentication_error_does_not_fallback_or_retry() -> None:
    """Verify authentication errors stop immediately and mark CONFIGURATION_INVALID."""
    registry = ProviderRegistry()
    auth_bad = MockAIProvider(provider_id="auth-bad", scenario="authentication_error")
    backup = MockAIProvider(provider_id="backup", scenario="success")
    registry.register_provider(auth_bad, priority=10)
    registry.register_provider(backup, priority=20)

    router = AIProviderRouter(registry)
    with pytest.raises(ProviderError) as exc_info:
        router.route(AIRequest(user_message="Hello"))

    assert exc_info.value.code == ProviderErrorCode.AUTHENTICATION_ERROR
    assert exc_info.value.fallback_allowed is False
    assert auth_bad.call_count == 1
    assert backup.call_count == 0
    assert registry.get_health_state("auth-bad") == ProviderHealthStatus.CONFIGURATION_INVALID


def test_all_providers_unavailable_raises() -> None:
    """Verify router raises ProviderError when no compatible healthy providers exist."""
    registry = ProviderRegistry()
    router = AIProviderRouter(registry)
    with pytest.raises(ProviderError) as exc_info:
        router.route(AIRequest(user_message="Hello"))
    assert exc_info.value.code == ProviderErrorCode.MODEL_UNAVAILABLE


def test_orchestrator_to_provider_router_preserves_safety_during_fallback() -> None:
    """Verify orchestrator -> router flow preserves safety_override across fallback."""
    orch = orchestrate("I want to end my life.", language="ur-en", journey_phase="Emotional Safety")
    req = build_provider_request("I want to end my life.", orch)

    assert req.safety_context["safety_override"] is True
    assert req.safety_context["human_support_required"] is True
    assert req.user_language == "ur-en"

    registry = ProviderRegistry()
    primary = MockAIProvider(provider_id="primary", scenario="rate_limited")
    secondary = MockAIProvider(provider_id="secondary", scenario="success")
    registry.register_provider(primary, priority=10)
    registry.register_provider(secondary, priority=20)

    resp = AIProviderRouter(registry).route(req)
    assert resp.provider_id == "secondary"
    assert secondary.last_request is not None
    assert secondary.last_request.safety_context["safety_override"] is True
    assert resp.metadata["safety_override"] is True


def test_config_env_stubs_and_privacy_boundary() -> None:
    """Verify env config, unconnected provider stubs, and privacy boundary notes."""
    cfg = load_provider_config_from_env()
    assert "gemini" in cfg.default_priority_order
    assert len(PRIVACY_BOUNDARY_NOTES) >= 6

    for stub in (CloudflareProvider(),):
        assert stub.availability is False
        assert stub.health_check() is False
        with pytest.raises(NotImplementedError):
            stub.generate_response(AIRequest(user_message="test"))
