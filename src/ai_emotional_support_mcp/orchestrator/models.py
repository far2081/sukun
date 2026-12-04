"""Structured data models and replaceable protocols for conversation orchestration."""

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any, Protocol

from ai_emotional_support_mcp.policy.response_modes import ResponseMode


class ConversationIntent(StrEnum):
    """Conversational intent categories (not clinical diagnoses)."""

    VENTING = "VENTING"
    SEEKING_EMOTIONAL_SUPPORT = "SEEKING_EMOTIONAL_SUPPORT"
    SEEKING_ADVICE = "SEEKING_ADVICE"
    SEEKING_PROBLEM_SOLVING = "SEEKING_PROBLEM_SOLVING"
    SEEKING_INFORMATION = "SEEKING_INFORMATION"
    REFLECTION = "REFLECTION"
    DECISION_SUPPORT = "DECISION_SUPPORT"
    RELATIONSHIP_SUPPORT = "RELATIONSHIP_SUPPORT"
    GRIEF_SUPPORT = "GRIEF_SUPPORT"
    STRESS_SUPPORT = "STRESS_SUPPORT"
    CRISIS_SUPPORT = "CRISIS_SUPPORT"
    CASUAL_CONVERSATION = "CASUAL_CONVERSATION"
    UNCLEAR = "UNCLEAR"


class EmotionalDirection(StrEnum):
    """Direction of emotional intensity across turns."""

    INCREASING = "increasing"
    DECREASING = "decreasing"
    STABLE = "stable"
    MIXED = "mixed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class IntentResult:
    """Structured output from an intent classifier."""

    intent: ConversationIntent
    matched_signals: tuple[str, ...]
    confidence_note: str
    is_clinical_diagnosis: bool = False


@dataclass(frozen=True)
class EmotionalContext:
    """Structured emotional context with explicit uncertainty."""

    primary_emotion: str
    secondary_emotions: tuple[str, ...]
    emotional_intensity: str
    emotional_direction: EmotionalDirection
    uncertainty: float
    evidence: tuple[str, ...]
    detected_patterns: tuple[str, ...] = ()
    is_inferred_tentative: bool = True


@dataclass(frozen=True)
class ResponseStrategy:
    """Selected response strategy for the future AI model."""

    primary_mode: ResponseMode
    secondary_mode: ResponseMode | None
    rationale: str
    question_allowed: bool
    advice_allowed: bool
    recommended_response_length: str
    knowledge_topics: tuple[str, ...]
    avoid_behaviors: tuple[str, ...]
    safety_override: bool = False
    selected_approach: str = "person_centered"
    secondary_approach: str | None = "active_listening"
    patient_need: str = "listening"
    allow_silence_or_pause: bool = True
    expose_approach_labels: bool = False


@dataclass(frozen=True)
class ConversationContext:
    """Lightweight, database-replaceable conversation context."""

    session_id: str = "default"
    user_language: str = "en"
    journey_phase: str = "Emotional Safety"
    recent_intent: str | None = None
    recent_emotions: tuple[str, ...] = ()
    recent_response_modes: tuple[str, ...] = ()
    user_preference: str = ""
    conversation_turn_count: int = 0
    safety_status: str = "NO_SAFETY_CONCERN"


@dataclass(frozen=True)
class ConversationOrchestrationResult:
    """Main structured handoff contract for a future external AI model."""

    safety: dict[str, Any]
    intent: IntentResult
    emotional_context: EmotionalContext
    journey_phase: str
    response_strategy: ResponseStrategy
    knowledge: list[dict[str, Any]]
    conversation_context: ConversationContext
    system_boundaries: dict[str, Any] = field(default_factory=dict)
    language_behavior: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert the full orchestration result to a JSON-serializable dictionary."""
        return asdict(self)


# ---------------------------------------------------------------------------
# Replaceable Extension Protocols
# ---------------------------------------------------------------------------


class SafetyClassifierProtocol(Protocol):
    """Protocol for future dedicated safety classification models."""

    def __call__(self, text: str, context: dict[str, Any] | None = None) -> dict[str, Any]: ...


class IntentClassifierProtocol(Protocol):
    """Protocol for future AI intent classifiers."""

    def __call__(
        self,
        text: str,
        safety_result: dict[str, Any],
        context: ConversationContext | None = None,
    ) -> IntentResult: ...


class EmotionClassifierProtocol(Protocol):
    """Protocol for future AI emotion classifiers."""

    def __call__(
        self,
        text: str,
        context: ConversationContext | None = None,
    ) -> EmotionalContext: ...


class KnowledgeRetrieverProtocol(Protocol):
    """Protocol for future vector/database knowledge retrievers."""

    def __call__(
        self,
        topic: str | None = None,
        approach: str | None = None,
        situation: str | None = None,
        language: str = "en",
        limit: int = 5,
    ) -> dict[str, Any]: ...
