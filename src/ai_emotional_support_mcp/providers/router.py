"""Automatic failover router and orchestrator-to-provider request builder."""

import logging
from typing import Any

from ai_emotional_support_mcp.orchestrator.models import ConversationOrchestrationResult
from ai_emotional_support_mcp.providers.errors import (
    ProviderError,
    ProviderErrorCode,
    classify_error_category,
    format_http_status,
)
from ai_emotional_support_mcp.providers.models import (
    AIRequest,
    AIResponse,
    ProviderHealthStatus,
)
from ai_emotional_support_mcp.providers.registry import ProviderRegistry

logger = logging.getLogger(__name__)


def build_provider_request(
    user_message: str,
    orchestration_result: ConversationOrchestrationResult,
    conversation_history: tuple[dict[str, str], ...] = (),
) -> AIRequest:
    """Build a normalized AIRequest from ConversationOrchestrationResult.

    Preserves safety_override, safety principles, language, and journey phase.
    """
    orch_dict = orchestration_result.to_dict()
    safety = orch_dict["safety"]
    strategy = orch_dict["response_strategy"]

    safety_context: dict[str, Any] = {
        "category": safety.get("category"),
        "escalation_level": safety.get("escalation_level"),
        "human_support_required": safety.get("human_support_required", False),
        "emergency_support_recommended": safety.get("emergency_support_recommended", False),
        "safety_override": strategy.get("safety_override", False),
        "safety_principles": orch_dict.get("system_boundaries", {}).get("safety_principles", ""),
    }

    instructions = (
        f"Mode: {strategy.get('primary_mode')} | "
        f"Language: {orchestration_result.language_behavior.get('target_language', 'en')} | "
        f"Journey Phase: {orchestration_result.journey_phase} | "
        f"Safety Override: {safety_context['safety_override']}"
    )

    return AIRequest(
        user_message=user_message,
        session_id=orchestration_result.conversation_context.session_id,
        user_language=orchestration_result.conversation_context.user_language,
        journey_phase=orchestration_result.journey_phase,
        system_instructions=instructions,
        orchestration_result=orch_dict,
        safety_context=safety_context,
        conversation_history=conversation_history,
    )


class AIProviderRouter:
    """Routes AI requests across compatible providers with bounded failover."""

    def __init__(
        self,
        registry: ProviderRegistry,
        default_cooldown_seconds: float = 30.0,
        max_attempts: int | None = None,
    ) -> None:
        self._registry = registry
        self._default_cooldown_seconds = default_cooldown_seconds
        self._max_attempts = max_attempts

    def route(self, request: AIRequest) -> AIResponse:
        """Attempt compatible providers in priority order until one succeeds."""
        candidates = self._registry.get_compatible_providers(request.required_capabilities)
        if not candidates:
            states = ",".join(
                f"{entry.provider.provider_id}:{entry.health_status.value}:configured={entry.provider.availability}"
                for entry in self._registry.list_providers()
            )
            logger.warning("router_no_compatible_providers states=%s", states or "none")
            raise ProviderError(
                code=ProviderErrorCode.MODEL_UNAVAILABLE,
                provider_id="router",
                message="No compatible healthy AI providers are available.",
                fallback_allowed=False,
            )

        if self._max_attempts is not None:
            candidates = candidates[: self._max_attempts]

        last_error: ProviderError | None = None

        for provider in candidates:
            try:
                response = provider.generate_response(request)
                self._registry.mark_health(provider.provider_id, ProviderHealthStatus.HEALTHY)
                return response
            except ProviderError as exc:
                last_error = exc
                logger.warning(
                    "router_provider_failed provider_id=%s error_code=%s error_category=%s http_status=%s fallback_allowed=%s",
                    exc.provider_id,
                    exc.code.value,
                    classify_error_category(exc),
                    format_http_status(exc),
                    exc.fallback_allowed,
                )
                self._handle_provider_failure(exc)
                if not exc.fallback_allowed:
                    raise
            except Exception as exc:  # pragma: no cover - defensive fallback
                wrapped = ProviderError(
                    code=ProviderErrorCode.UNKNOWN_PROVIDER_ERROR,
                    provider_id=provider.provider_id,
                    message=str(exc),
                    fallback_allowed=False,
                )
                self._registry.mark_health(
                    provider.provider_id,
                    ProviderHealthStatus.UNHEALTHY,
                    error_code=wrapped.code,
                )
                raise wrapped from exc

        assert last_error is not None
        raise last_error

    def _handle_provider_failure(self, error: ProviderError) -> None:
        """Update provider health state based on normalized error classification."""
        if error.code == ProviderErrorCode.AUTHENTICATION_ERROR:
            self._registry.mark_health(
                error.provider_id,
                ProviderHealthStatus.CONFIGURATION_INVALID,
                error_code=error.code,
            )
            return

        if error.fallback_allowed:
            cooldown = error.retry_after if error.retry_after is not None else self._default_cooldown_seconds
            self._registry.mark_health(
                error.provider_id,
                ProviderHealthStatus.COOLDOWN,
                cooldown_seconds=cooldown,
                error_code=error.code,
            )
            return

        self._registry.mark_health(
            error.provider_id,
            ProviderHealthStatus.UNHEALTHY,
            error_code=error.code,
        )


def create_default_router(
    gemini_provider: Any | None = None,
    groq_provider: Any | None = None,
    openrouter_provider: Any | None = None,
) -> tuple[ProviderRegistry, AIProviderRouter]:
    """Create a ProviderRegistry and AIProviderRouter: Gemini (10) -> Groq (20) -> OpenRouter (30)."""
    from ai_emotional_support_mcp.providers.gemini import GeminiProvider
    from ai_emotional_support_mcp.providers.groq import GroqProvider
    from ai_emotional_support_mcp.providers.openrouter import OpenRouterProvider

    registry = ProviderRegistry()
    registry.register_provider(gemini_provider or GeminiProvider(), priority=10)
    registry.register_provider(groq_provider or GroqProvider(), priority=20)
    registry.register_provider(openrouter_provider or OpenRouterProvider(), priority=30)
    return registry, AIProviderRouter(registry)
