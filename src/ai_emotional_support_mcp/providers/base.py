"""Provider protocol and unconnected future provider adapter stubs."""

from typing import Any, Protocol

from ai_emotional_support_mcp.providers.models import (
    AIRequest,
    AIResponse,
    ProviderCapability,
)


class AIProvider(Protocol):
    """Normalized interface for all AI model providers."""

    @property
    def provider_id(self) -> str: ...

    @property
    def model_id(self) -> str: ...

    @property
    def capabilities(self) -> frozenset[ProviderCapability]: ...

    @property
    def availability(self) -> bool: ...

    def generate_response(self, request: AIRequest) -> AIResponse: ...

    def health_check(self) -> bool: ...

    def usage_metadata(self) -> dict[str, Any]: ...


class _BaseAdapterStub:
    """Base stub for future external provider adapters (not connected in Step 6)."""

    def __init__(self, provider_id: str, model_id: str) -> None:
        self._provider_id = provider_id
        self._model_id = model_id

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def capabilities(self) -> frozenset[ProviderCapability]:
        return frozenset({ProviderCapability.TEXT_GENERATION})

    @property
    def availability(self) -> bool:
        return False

    def generate_response(self, request: AIRequest) -> AIResponse:
        raise NotImplementedError(
            f"External provider '{self._provider_id}' is not connected in Step 6."
        )

    def health_check(self) -> bool:
        return False

    def usage_metadata(self) -> dict[str, Any]:
        return {"provider_id": self._provider_id, "model_id": self._model_id, "connected": False}


class CloudflareProvider(_BaseAdapterStub):
    """Future Cloudflare Workers AI provider adapter stub."""

    def __init__(self, model_id: str = "cloudflare-placeholder") -> None:
        super().__init__("cloudflare", model_id)
