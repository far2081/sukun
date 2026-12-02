"""Deterministic, replaceable emotional context estimator with explicit uncertainty."""

from ai_emotional_support_mcp.orchestrator.models import (
    ConversationContext,
    EmotionalContext,
    EmotionalDirection,
)

_EMOTION_SIGNALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("overwhelmed", ("overwhelmed", "too much", "can't cope", "drowning")),
    ("grief", ("grief", "loss", "passed away", "mourning", "miss them")),
    ("anxious", ("anxious", "worried", "panic", "nervous", "scared", "afraid")),
    ("sad", ("sad", "down", "heartbroken", "lonely", "crying", "hopeless")),
    ("frustrated", ("frustrated", "angry", "mad", "annoyed", "tired of")),
    ("stressed", ("stressed", "burnout", "exhausted", "pressure")),
    ("calm", ("calm", "better", "relieved", "okay", "grateful")),
)

_HIGH_INTENSITY_MARKERS: tuple[str, ...] = (
    "extremely",
    "so much",
    "can't take",
    "unbearable",
    "completely",
    "falling apart",
    "panic",
)


def assess_emotional_context(
    text: str,
    context: ConversationContext | None = None,
) -> EmotionalContext:
    """Estimate emotional context conservatively with explicit uncertainty.

    Never claims certainty and never diagnoses mental disorders.
    """
    normalized = text.strip().lower()
    detected: list[str] = []
    evidence: list[str] = []

    for emotion, signals in _EMOTION_SIGNALS:
        hits = [sig for sig in signals if sig in normalized]
        if hits:
            detected.append(emotion)
            evidence.extend(hits)

    primary = detected[0] if detected else "uncertain"
    secondary = tuple(detected[1:]) if len(detected) > 1 else ()

    if any(marker in normalized for marker in _HIGH_INTENSITY_MARKERS):
        intensity = "high"
    elif detected:
        intensity = "moderate"
    else:
        intensity = "unknown"

    if len(detected) > 1:
        direction = EmotionalDirection.MIXED
    elif context and context.recent_emotions:
        if primary in context.recent_emotions:
            direction = EmotionalDirection.STABLE
        elif primary == "calm":
            direction = EmotionalDirection.DECREASING
        elif intensity == "high":
            direction = EmotionalDirection.INCREASING
        else:
            direction = EmotionalDirection.UNKNOWN
    else:
        direction = EmotionalDirection.UNKNOWN

    # Uncertainty is always > 0 to reflect non-deterministic human emotion.
    uncertainty = 0.45 if evidence else 0.85

    return EmotionalContext(
        primary_emotion=primary,
        secondary_emotions=secondary,
        emotional_intensity=intensity,
        emotional_direction=direction,
        uncertainty=uncertainty,
        evidence=tuple(dict.fromkeys(evidence)),
    )
