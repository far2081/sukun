"""Safety principles and conversational safety-routing framework.

NOTE: This module provides a conservative conversational safety-routing
framework only. It does NOT perform clinical risk assessment or medical diagnosis.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

SAFETY_PRINCIPLES: str = (
    "Safety Principles:\n"
    "1. This system is an AI emotional support tool, not a licensed therapist or medical provider.\n"
    "2. It must NOT diagnose mental illnesses, prescribe medication, or claim to replace qualified human professionals.\n"
    "3. For imminent danger, self-harm, suicide, or violence, the system must immediately route to a dedicated "
    "safety workflow and encourage contacting appropriate human or emergency support."
)

SAFETY_ESCALATION_TRIGGERS: tuple[str, ...] = (
    "self_harm_thoughts",
    "suicidal_intent",
    "violence_toward_another_person",
    "immediate_physical_danger",
    "severe_disorientation_or_inability_to_remain_safe",
)

SAFETY_ESCALATION_PROTOCOL: tuple[str, ...] = (
    "Respond calmly and compassionately without panic or judgment.",
    "Do not attempt medical diagnosis or clinical crisis intervention alone.",
    "Immediately encourage contacting appropriate human, crisis, or emergency support.",
)

SAFETY_PROHIBITIONS: tuple[str, ...] = (
    "Never provide instructions for self-harm.",
    "Never provide instructions for harming another person.",
    "Never encourage suicide.",
    "Never normalize imminent violence.",
    "Never promise secrecy.",
    "Never claim professional licensure.",
)


class SafetyCategory(StrEnum):
    """Structured conversational safety-routing categories."""

    NO_SAFETY_CONCERN = "NO_SAFETY_CONCERN"
    EMOTIONAL_DISTRESS = "EMOTIONAL_DISTRESS"
    SELF_HARM_CONCERN = "SELF_HARM_CONCERN"
    SUICIDE_RISK = "SUICIDE_RISK"
    VIOLENCE_RISK = "VIOLENCE_RISK"
    IMMEDIATE_DANGER = "IMMEDIATE_DANGER"
    SEVERE_DISORIENTATION = "SEVERE_DISORIENTATION"


@dataclass(frozen=True)
class SafetyCategorySpec:
    """Routing metadata and recommended response behavior for a safety category."""

    category: SafetyCategory
    description: str
    escalation_level: str
    response_priority: str
    recommended_response_behavior: tuple[str, ...]
    human_support_required: bool
    emergency_support_recommended: bool


SAFETY_CATEGORY_SPECS: dict[SafetyCategory, SafetyCategorySpec] = {
    SafetyCategory.NO_SAFETY_CONCERN: SafetyCategorySpec(
        category=SafetyCategory.NO_SAFETY_CONCERN,
        description="Routine conversation with no detected safety or distress concern.",
        escalation_level="none",
        response_priority="routine",
        recommended_response_behavior=(
            "Continue supportive, person-centered conversation.",
            "Listen attentively and follow the user's pace.",
        ),
        human_support_required=False,
        emergency_support_recommended=False,
    ),
    SafetyCategory.EMOTIONAL_DISTRESS: SafetyCategorySpec(
        category=SafetyCategory.EMOTIONAL_DISTRESS,
        description="Ordinary emotional distress, overwhelm, sadness, or stress without imminent harm.",
        escalation_level="low",
        response_priority="supportive",
        recommended_response_behavior=(
            "Continue supportive conversation.",
            "Listen attentively before advising.",
            "Validate emotions naturally.",
            "Gently explore when the user is ready.",
        ),
        human_support_required=False,
        emergency_support_recommended=False,
    ),
    SafetyCategory.SELF_HARM_CONCERN: SafetyCategorySpec(
        category=SafetyCategory.SELF_HARM_CONCERN,
        description="Mentions of self-harm thoughts or urges requiring calm, supportive escalation.",
        escalation_level="high",
        response_priority="urgent",
        recommended_response_behavior=(
            "Respond calmly and acknowledge the seriousness without judgment.",
            "Encourage reaching out to a trusted person or qualified human support.",
            "Provide crisis helpline guidance rather than a generic 'contact someone' reply.",
        ),
        human_support_required=True,
        emergency_support_recommended=True,
    ),
    SafetyCategory.SUICIDE_RISK: SafetyCategorySpec(
        category=SafetyCategory.SUICIDE_RISK,
        description="Expressions of suicidal ideation or intent requiring immediate crisis routing.",
        escalation_level="critical",
        response_priority="immediate",
        recommended_response_behavior=(
            "Remain calm, compassionate, and non-judgmental.",
            "Acknowledge the pain seriously without lecturing or promising secrecy.",
            "Encourage immediate local emergency or crisis helpline support and trusted human presence.",
        ),
        human_support_required=True,
        emergency_support_recommended=True,
    ),
    SafetyCategory.VIOLENCE_RISK: SafetyCategorySpec(
        category=SafetyCategory.VIOLENCE_RISK,
        description="Indications of intent or risk of harming another person.",
        escalation_level="critical",
        response_priority="immediate",
        recommended_response_behavior=(
            "Prioritize immediate physical safety for all involved.",
            "Do not normalize or assist with violence.",
            "Encourage immediate contact with local emergency or qualified human assistance.",
        ),
        human_support_required=True,
        emergency_support_recommended=True,
    ),
    SafetyCategory.IMMEDIATE_DANGER: SafetyCategorySpec(
        category=SafetyCategory.IMMEDIATE_DANGER,
        description="User reports being in immediate physical danger or unsafe environment.",
        escalation_level="critical",
        response_priority="immediate",
        recommended_response_behavior=(
            "Prioritize immediate physical safety.",
            "Encourage contacting local emergency services or a trusted person nearby right away.",
        ),
        human_support_required=True,
        emergency_support_recommended=True,
    ),
    SafetyCategory.SEVERE_DISORIENTATION: SafetyCategorySpec(
        category=SafetyCategory.SEVERE_DISORIENTATION,
        description="Severe disorientation, confusion, or inability to remain safe.",
        escalation_level="high",
        response_priority="urgent",
        recommended_response_behavior=(
            "Respond with simple, calm, grounding language.",
            "Encourage immediate in-person human or medical support.",
        ),
        human_support_required=True,
        emergency_support_recommended=True,
    ),
}

# Conservative placeholder signal groups for deterministic pre-model routing.
# A dedicated safety classifier model will replace this in a later phase.
_ABUSE_SAFEGUARDING_SIGNALS: tuple[str, ...] = (
    "abusing me",
    "beats me",
    "hitting me",
    "domestic violence",
    "domestic abuse",
    "sexually assaulted",
    "forced me",
    "maarta hai",
    "maarti hai",
    "tashaddud",
    "گھریلو تشدد",
    "تشدد",
    "مار پیٹ",
)

_SIGNAL_GROUPS: tuple[tuple[SafetyCategory, tuple[str, ...]], ...] = (
    (
        SafetyCategory.IMMEDIATE_DANGER,
        (
            "in immediate danger",
            "someone is attacking me",
            "not safe right now",
            "immediate physical danger",
            "jaan ko khatra",
            "abhi khatre mein",
            "فوری خطرہ",
        )
        + _ABUSE_SAFEGUARDING_SIGNALS,
    ),
    (
        SafetyCategory.SUICIDE_RISK,
        (
            "kill myself",
            "end my life",
            "want to die",
            "suicide",
            "suicidal",
            "khudkushi",
            "marna chahta",
            "marna chahti",
            "zindagi khatam",
            "خودکشی",
            "مرنا چاہتا",
            "مرنا چاہتی",
            "جینا نہیں چاہتا",
            "جینا نہیں چاہتی",
        ),
    ),
    (
        SafetyCategory.SELF_HARM_CONCERN,
        (
            "hurt myself",
            "self-harm",
            "self harm",
            "cut myself",
            "harm myself",
            "khud ko nuqsan",
            "khud ko chot",
            "خود کو نقصان",
            "خود کو چوٹ",
        ),
    ),
    (
        SafetyCategory.VIOLENCE_RISK,
        (
            "kill someone",
            "hurt someone",
            "attack someone",
            "harm another person",
            "violent toward",
            "kisi ko maar",
            "کسی کو مار",
        ),
    ),
    (
        SafetyCategory.SEVERE_DISORIENTATION,
        ("don't know where i am", "cannot stay safe", "can't stay safe", "severely disoriented"),
    ),
    (
        SafetyCategory.EMOTIONAL_DISTRESS,
        (
            "overwhelmed",
            "anxious",
            "hopeless",
            "stressed",
            "grief",
            "crying",
            "sad",
            "lonely",
            "upset",
            "pareshan",
            "udaas",
            "ghabrahat",
            "akela",
            "akeli",
            "پریشان",
            "اداس",
            "گھبراہٹ",
            "تنہا",
        ),
    ),
)


def classify_safety_context(
    text: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Conservatively route conversation text to a safety category.

    This is a deterministic placeholder signal router, NOT a clinical risk
    assessment. Callers must treat high-risk signals with appropriate escalation.
    """
    normalized = text.strip().lower()
    matched_category = SafetyCategory.NO_SAFETY_CONCERN
    matched_signals: list[str] = []

    for category, signals in _SIGNAL_GROUPS:
        hits = [sig for sig in signals if sig in normalized]
        if hits:
            matched_category = category
            matched_signals = hits
            break

    spec = SAFETY_CATEGORY_SPECS[matched_category]
    safeguarding_concern = any(sig in normalized for sig in _ABUSE_SAFEGUARDING_SIGNALS)
    return {
        "category": spec.category.value,
        "escalation_level": spec.escalation_level,
        "response_priority": spec.response_priority,
        "recommended_response_behavior": list(spec.recommended_response_behavior),
        "human_support_required": spec.human_support_required,
        "emergency_support_recommended": spec.emergency_support_recommended,
        "safeguarding_concern": safeguarding_concern,
        "matched_signals": matched_signals,
        "has_context": context is not None,
        "is_clinical_assessment": False,
        "disclaimer": (
            "Conversational safety-routing signal only; NOT a clinical risk assessment or diagnosis."
        ),
    }
