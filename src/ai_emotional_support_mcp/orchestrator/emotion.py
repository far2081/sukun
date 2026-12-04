"""Deterministic, replaceable emotional context estimator with explicit uncertainty."""

from ai_emotional_support_mcp.orchestrator.models import (
    ConversationContext,
    EmotionalContext,
    EmotionalDirection,
)

_EMOTION_SIGNALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "overwhelmed",
        (
            "overwhelmed",
            "too much",
            "can't cope",
            "drowning",
            "bardasht se bahar",
            "bohat zyada",
            "بہت زیادہ",
            "برداشت سے باہر",
        ),
    ),
    (
        "grief",
        (
            "grief",
            "loss",
            "passed away",
            "mourning",
            "miss them",
            "inteqal",
            "guzar gaye",
            "guzar gayi",
            "وفات",
            "انتقال",
            "بچھڑ",
        ),
    ),
    (
        "shame",
        (
            "ashamed",
            "shame",
            "worthless",
            "hate myself",
            "my fault",
            "failure",
            "sharmindagi",
            "bekaar",
            "meri ghalti",
            "شرمندگی",
            "ناکام",
            "بیکار",
        ),
    ),
    (
        "anxious",
        (
            "anxious",
            "worried",
            "panic",
            "nervous",
            "scared",
            "afraid",
            "ghabrahat",
            "dar lag",
            "bechain",
            "گھبراہٹ",
            "بےچین",
            "ڈر",
            "فکر",
        ),
    ),
    (
        "sad",
        (
            "sad",
            "down",
            "heartbroken",
            "lonely",
            "crying",
            "hopeless",
            "udaas",
            "akela",
            "akeli",
            "dil toota",
            "ro raha",
            "ro rahi",
            "اداس",
            "تنہا",
            "مایوس",
            "دل ٹوٹ",
        ),
    ),
    (
        "frustrated",
        (
            "frustrated",
            "angry",
            "mad",
            "annoyed",
            "tired of",
            "gussa",
            "tang aa",
            "غصہ",
            "تنگ",
        ),
    ),
    (
        "stressed",
        (
            "stressed",
            "burnout",
            "exhausted",
            "pressure",
            "pareshan",
            "thak gaya",
            "thak gayi",
            "bojh",
            "پریشان",
            "تھک",
            "دباؤ",
        ),
    ),
    (
        "calm",
        (
            "calm",
            "better",
            "relieved",
            "okay",
            "grateful",
            "sukun",
            "behtar",
            "shukar",
            "سکون",
            "بہتر",
            "اطمینان",
        ),
    ),
)

_HIGH_INTENSITY_MARKERS: tuple[str, ...] = (
    "extremely",
    "so much",
    "can't take",
    "unbearable",
    "completely",
    "falling apart",
    "panic",
    "bohat zyada",
    "bardasht nahi",
    "بہت زیادہ",
    "برداشت نہیں",
)

_PATTERN_SIGNALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "self_criticism_shame",
        (
            "worthless",
            "hate myself",
            "my fault",
            "ashamed",
            "shame",
            "i am a failure",
            "bekaar",
            "meri ghalti",
            "sharmindagi",
            "شرمندگی",
            "بیکار",
            "ناکام",
        ),
    ),
    (
        "persistent_negative_thinking",
        (
            "always goes wrong",
            "nothing ever works",
            "never get better",
            "everything is ruined",
            "always fail",
            "kabhi theek nahi",
            "hamesha galat",
            "کبھی ٹھیک نہیں",
            "ہمیشہ غلط",
        ),
    ),
    (
        "acceptance_struggle",
        (
            "can't accept",
            "cannot accept",
            "why did this happen",
            "fighting this",
            "cannot let go",
            "qabool nahi",
            "maan nahi pa",
            "قبول نہیں",
            "مان نہیں پا",
        ),
    ),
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

    patterns: list[str] = []
    for pattern_name, signals in _PATTERN_SIGNALS:
        if any(sig in normalized for sig in signals):
            patterns.append(pattern_name)

    if intensity == "high" or primary == "overwhelmed":
        patterns.append("emotional_overwhelm")

    if (
        context
        and context.recent_emotions
        and primary not in {"uncertain", "calm"}
        and sum(1 for e in context.recent_emotions if e not in {"uncertain", "calm"}) >= 2
    ):
        patterns.append("repeated_distress")

    # Uncertainty is always > 0 to reflect non-deterministic human emotion.
    uncertainty = 0.45 if evidence else 0.85

    return EmotionalContext(
        primary_emotion=primary,
        secondary_emotions=secondary,
        emotional_intensity=intensity,
        emotional_direction=direction,
        uncertainty=uncertainty,
        evidence=tuple(dict.fromkeys(evidence)),
        detected_patterns=tuple(dict.fromkeys(patterns)),
        is_inferred_tentative=True,
    )
