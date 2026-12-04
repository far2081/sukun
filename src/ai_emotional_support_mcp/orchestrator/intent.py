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
        (
            "passed away",
            "died",
            "grief",
            "mourning",
            "lost my",
            "funeral",
            "bereavement",
            "inteqal",
            "guzar gaye",
            "guzar gayi",
            "وفات",
            "انتقال",
        ),
    ),
    (
        ConversationIntent.RELATIONSHIP_SUPPORT,
        (
            "partner",
            "spouse",
            "wife",
            "husband",
            "friend",
            "family",
            "relationship",
            "argument",
            "conflict",
            "breakup",
            "rishta",
            "ghar walay",
            "shohar",
            "biwi",
            "dost",
            "رشتہ",
            "خاندان",
            "لڑائی",
            "جھگڑا",
        ),
    ),
    (
        ConversationIntent.STRESS_SUPPORT,
        (
            "stressed",
            "burnout",
            "overworked",
            "deadline",
            "pressure",
            "exhausted",
            "overwhelmed",
            "pareshan",
            "thak gaya",
            "thak gayi",
            "bojh",
            "پریشان",
            "دباؤ",
            "تھکن",
        ),
    ),
    (
        ConversationIntent.SEEKING_PROBLEM_SOLVING,
        (
            "how do i fix",
            "solve this",
            "action plan",
            "steps to",
            "practical solution",
            "solve",
            "kaise hal",
            "hal batao",
            "کیسے حل",
        ),
    ),
    (
        ConversationIntent.SEEKING_ADVICE,
        (
            "what should i do",
            "give me advice",
            "any advice",
            "recommend",
            "suggest",
            "advise me",
            "kya karun",
            "kya karna chahiye",
            "mashwara",
            "کیا کروں",
            "مشورہ",
        ),
    ),
    (
        ConversationIntent.DECISION_SUPPORT,
        ("should i", "decide", "decision", "choice between", "torn between", "what option", "faisla", "فیصلہ"),
    ),
    (
        ConversationIntent.SEEKING_INFORMATION,
        ("what is", "how does", "can you explain", "tell me about", "information on", "kya hai", "samjhao"),
    ),
    (
        ConversationIntent.REFLECTION,
        (
            "i realized",
            "looking back",
            "i've been thinking",
            "i have been thinking",
            "thinking about why",
            "pattern",
            "reflecting on",
            "soch raha",
            "soch rahi",
            "mehsoos hua",
            "سوچ رہا",
            "سوچ رہی",
        ),
    ),
    (
        ConversationIntent.VENTING,
        (
            "just need to vent",
            "venting",
            "let it out",
            "nobody listens",
            "so frustrated",
            "tired of",
            "just listen",
            "bas suno",
            "sirf sun lo",
            "mashwara nahi",
            "باس سنو",
            "صرف سن لو",
            "کوئی نہیں سنتا",
        ),
    ),
    (
        ConversationIntent.SEEKING_EMOTIONAL_SUPPORT,
        (
            "need support",
            "feel alone",
            "feel sad",
            "hurting",
            "scared",
            "anxious",
            "upset",
            "crying",
            "udaas",
            "akela",
            "akeli",
            "ghabrahat",
            "اداس",
            "تنہا",
            "گھبراہٹ",
        ),
    ),
    (
        ConversationIntent.CASUAL_CONVERSATION,
        ("hello", "hi ", "hey", "how are you", "good morning", "good evening", "assalam", "salam", "السلام"),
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

    listen_only_signals = (
        "just listen",
        "don't want advice",
        "bas suno",
        "sirf sun lo",
        "mashwara nahi",
        "باس سنو",
        "صرف سن لو",
    )
    listen_hits = tuple(sig for sig in listen_only_signals if sig in normalized)
    if listen_hits:
        return IntentResult(
            intent=ConversationIntent.VENTING,
            matched_signals=listen_hits,
            confidence_note="User explicitly requested listening without unsolicited advice.",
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
