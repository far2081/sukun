"""Deterministic, replaceable conversation intent classifier."""

from typing import Any

from ai_emotional_support_mcp.orchestrator.models import (
    ConversationContext,
    ConversationIntent,
    IntentResult,
)

_INTENT_SIGNALS: tuple[tuple[ConversationIntent, tuple[str, ...]], ...] = (
    (
        ConversationIntent.GRIEF_SUPPORT,
        ("passed away", "died", "grief", "mourning", "lost my", "funeral", "bereavement"),
    ),
    (
        ConversationIntent.RELATIONSHIP_SUPPORT,
        ("partner", "spouse", "wife", "husband", "friend", "family", "relationship", "argument", "conflict", "breakup"),
    ),
    (
        ConversationIntent.STRESS_SUPPORT,
        ("stressed", "burnout", "overworked", "deadline", "pressure", "exhausted", "overwhelmed"),
    ),
    (
        ConversationIntent.SEEKING_PROBLEM_SOLVING,
        ("how do i fix", "solve this", "action plan", "steps to", "practical solution", "solve"),
    ),
    (
        ConversationIntent.SEEKING_ADVICE,
        ("what should i do", "give me advice", "any advice", "recommend", "suggest", "advise me"),
    ),
    (
        ConversationIntent.DECISION_SUPPORT,
        ("should i", "decide", "decision", "choice between", "torn between", "what option"),
    ),
    (
        ConversationIntent.SEEKING_INFORMATION,
        ("what is", "how does", "can you explain", "tell me about", "information on"),
    ),
    (
        ConversationIntent.REFLECTION,
        ("i realized", "looking back", "i've been thinking", "pattern", "reflecting on"),
    ),
    (
        ConversationIntent.VENTING,
        ("just need to vent", "venting", "let it out", "nobody listens", "so frustrated", "tired of"),
    ),
    (
        ConversationIntent.SEEKING_EMOTIONAL_SUPPORT,
        ("need support", "feel alone", "feel sad", "hurting", "scared", "anxious", "upset", "crying"),
    ),
    (
        ConversationIntent.CASUAL_CONVERSATION,
        ("hello", "hi ", "hey", "how are you", "good morning", "good evening"),
    ),
)


def classify_intent(
    text: str,
    safety_result: dict[str, Any],
    context: ConversationContext | None = None,
) -> IntentResult:
    """Classify conversational intent using deterministic signals.

    This is not a clinical diagnosis and is designed to be replaced by an AI
    intent classifier in a later phase.
    """
    if safety_result.get("human_support_required"):
        return IntentResult(
            intent=ConversationIntent.CRISIS_SUPPORT,
            matched_signals=tuple(safety_result.get("matched_signals", ())),
            confidence_note="Routed to CRISIS_SUPPORT due to elevated safety signal.",
        )

    normalized = f" {text.strip().lower()} "
    if not normalized.strip():
        return IntentResult(
            intent=ConversationIntent.UNCLEAR,
            matched_signals=(),
            confidence_note="Empty or whitespace-only input.",
        )

    for intent, signals in _INTENT_SIGNALS:
        hits = tuple(sig.strip() for sig in signals if sig in normalized)
        if hits:
            return IntentResult(
                intent=intent,
                matched_signals=hits,
                confidence_note="Deterministic keyword signal match; replaceable by AI classifier.",
            )

    if context and context.recent_intent:
        return IntentResult(
            intent=ConversationIntent.SEEKING_EMOTIONAL_SUPPORT,
            matched_signals=(),
            confidence_note="Defaulted to supportive listening based on ongoing session.",
        )

    return IntentResult(
        intent=ConversationIntent.UNCLEAR,
        matched_signals=(),
        confidence_note="No explicit intent signal matched.",
    )
