"""Deterministic local mock provider for testing failover without external APIs."""

from typing import Any

from ai_emotional_support_mcp.providers.errors import ProviderError, ProviderErrorCode
from ai_emotional_support_mcp.providers.models import (
    AIRequest,
    AIResponse,
    AIUsage,
    ProviderCapability,
)

_SCENARIO_ERRORS: dict[str, tuple[ProviderErrorCode, str]] = {
    "rate_limited": (ProviderErrorCode.RATE_LIMITED, "Simulated 429 rate limit."),
    "quota_exceeded": (ProviderErrorCode.QUOTA_EXCEEDED, "Simulated quota exceeded."),
    "timeout": (ProviderErrorCode.TIMEOUT, "Simulated request timeout."),
    "server_error": (ProviderErrorCode.SERVER_ERROR, "Simulated 500 server error."),
    "model_unavailable": (ProviderErrorCode.MODEL_UNAVAILABLE, "Simulated model unavailable."),
    "authentication_error": (ProviderErrorCode.AUTHENTICATION_ERROR, "Simulated invalid credentials."),
    "invalid_request": (ProviderErrorCode.INVALID_REQUEST, "Simulated malformed request."),
}


class MockAIProvider:
    """Deterministic mock AI provider supporting success and failure scenarios."""

    def __init__(
        self,
        provider_id: str = "mock-provider",
        model_id: str = "mock-model-v1",
        scenario: str = "success",
        capabilities: frozenset[ProviderCapability] | None = None,
        available: bool = True,
        retry_after: float | None = None,
    ) -> None:
        self._provider_id = provider_id
        self._model_id = model_id
        self.scenario = scenario
        self._capabilities = capabilities or frozenset({ProviderCapability.TEXT_GENERATION})
        self._available = available
        self._retry_after = retry_after
        self.call_count = 0
        self.last_request: AIRequest | None = None

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def capabilities(self) -> frozenset[ProviderCapability]:
        return self._capabilities

    @property
    def availability(self) -> bool:
        return self._available

    def generate_response(self, request: AIRequest) -> AIResponse:
        self.call_count += 1
        self.last_request = request

        if self.scenario != "success":
            code, msg = _SCENARIO_ERRORS.get(
                self.scenario,
                (ProviderErrorCode.UNKNOWN_PROVIDER_ERROR, f"Unknown scenario: {self.scenario}"),
            )
            raise ProviderError(
                code=code,
                provider_id=self._provider_id,
                message=msg,
                retry_after=self._retry_after,
                original_error_metadata={"scenario": self.scenario},
            )

        return AIResponse(
            text=f"[mock:{self._provider_id}] Acknowledged ({request.user_language}): {request.user_message}",
            provider_id=self._provider_id,
            model_id=self._model_id,
            finish_reason="stop",
            usage=AIUsage(
                input_tokens=max(1, len(request.user_message.split())),
                output_tokens=12,
                total_tokens=max(1, len(request.user_message.split())) + 12,
                estimated_cost=0.0,
                currency="USD",
                provider_id=self._provider_id,
                model_id=self._model_id,
            ),
            latency_ms=5.0,
            request_id=f"mock-req-{self.call_count}",
            metadata={
                "safety_override": request.safety_context.get("safety_override", False),
                "journey_phase": request.journey_phase,
            },
        )

    def health_check(self) -> bool:
        return self._available and self.scenario == "success"

    def usage_metadata(self) -> dict[str, Any]:
        return {
            "provider_id": self._provider_id,
            "model_id": self._model_id,
            "call_count": self.call_count,
        }
