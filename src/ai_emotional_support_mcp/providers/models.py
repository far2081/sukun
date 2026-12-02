"""Provider-neutral request, response, capability, usage, and privacy models."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ProviderCapability(StrEnum):
    """Capabilities that an AI provider may declare."""

    TEXT_GENERATION = "text_generation"
    STREAMING_TEXT = "streaming_text"
    STRUCTURED_OUTPUT = "structured_output"
    TOOL_CALLING = "tool_calling"
    VISION = "vision"
    AUDIO_INPUT = "audio_input"
    AUDIO_OUTPUT = "audio_output"
    REALTIME_VOICE = "realtime_voice"


class ProviderHealthStatus(StrEnum):
    """Operational health state of a registered provider."""

    HEALTHY = "HEALTHY"
    COOLDOWN = "COOLDOWN"
    UNHEALTHY = "UNHEALTHY"
    CONFIGURATION_INVALID = "CONFIGURATION_INVALID"
    DISABLED = "DISABLED"


PRIVACY_BOUNDARY_NOTES: tuple[str, ...] = (
    "API keys must remain strictly server-side.",
    "Browser clients must never receive provider secrets.",
    "Provider requests may contain sensitive emotional support conversation content.",
    "Provider privacy and data-retention terms must be reviewed before production use.",
    "Free-tier providers are not automatically suitable for sensitive production conversations.",
    "Provider selection must eventually enforce privacy policy restrictions.",
)


@dataclass(frozen=True)
class AIUsage:
    """Normalized token and cost tracking metadata."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0
    currency: str = "USD"
    provider_id: str = ""
    model_id: str = ""


@dataclass(frozen=True)
class AIRequest:
    """Provider-independent request carrying orchestration and safety context."""

    user_message: str
    session_id: str = "default"
    user_language: str = "en"
    journey_phase: str = "Emotional Safety"
    system_instructions: str = ""
    orchestration_result: dict[str, Any] = field(default_factory=dict)
    safety_context: dict[str, Any] = field(default_factory=dict)
    conversation_history: tuple[dict[str, str], ...] = ()
    required_capabilities: tuple[ProviderCapability, ...] = (
        ProviderCapability.TEXT_GENERATION,
    )
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AIResponse:
    """Provider-independent normalized AI response."""

    text: str
    provider_id: str
    model_id: str
    finish_reason: str
    usage: AIUsage
    latency_ms: float
    request_id: str
    metadata: dict[str, Any] = field(default_factory=dict)
