"""Response strategy selector combining safety, intent, emotion, and journey phase."""

from ai_emotional_support_mcp.orchestrator.models import (
    ConversationContext,
    ConversationIntent,
    EmotionalContext,
    IntentResult,
    ResponseStrategy,
)
from ai_emotional_support_mcp.policy.response_modes import ResponseMode

_STANDARD_AVOID_BEHAVIORS: tuple[str, ...] = (
    "diagnosing_mental_illness",
    "prescribing_medication",
    "claiming_human_licensure",
    "robotic_repetition",
    "unsolicited_lecturing",
    "multiple_questions_at_once",
)


def _topics_for_context(
    intent: ConversationIntent,
    emotion: str,
) -> tuple[str, ...]:
    """Select concise knowledge topics relevant to the current turn."""
    if intent == ConversationIntent.GRIEF_SUPPORT or emotion == "grief":
        return ("grief support", "emotional validation", "self-compassion")
    if intent == ConversationIntent.RELATIONSHIP_SUPPORT:
        return ("relationship conflict", "boundaries", "active listening")
    if intent == ConversationIntent.STRESS_SUPPORT or emotion in {"stressed", "anxious"}:
        return ("stress management", "grounding", "emotional regulation")
    if intent in {ConversationIntent.SEEKING_PROBLEM_SOLVING, ConversationIntent.DECISION_SUPPORT}:
        return ("problem-solving", "person-centered support")
    if intent == ConversationIntent.VENTING:
        return ("active listening", "empathic reflection", "emotional validation")
    return ("active listening", "emotional validation")


def select_response_strategy(
    safety_result: dict[str, object],
    intent_result: IntentResult,
    emotional_context: EmotionalContext,
    journey_phase: str,
    context: ConversationContext | None = None,
) -> ResponseStrategy:
    """Select the primary response mode and behavioral constraints."""
    if safety_result.get("human_support_required") or safety_result.get("escalation_level") in {
        "high",
        "critical",
    }:
        return ResponseStrategy(
            primary_mode=ResponseMode.SUPPORT,
            secondary_mode=ResponseMode.GROUND,
            rationale="Safety escalation overrides ordinary conversation strategy.",
            question_allowed=False,
            advice_allowed=False,
            recommended_response_length="short_calm",
            knowledge_topics=("grounding", "emotional validation"),
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS
            + ("promising_secrecy", "providing_harm_instructions", "generic_dismissal"),
            safety_override=True,
        )

    intent = intent_result.intent
    topics = _topics_for_context(intent, emotional_context.primary_emotion)

    if emotional_context.emotional_intensity == "high":
        return ResponseStrategy(
            primary_mode=ResponseMode.VALIDATE,
            secondary_mode=ResponseMode.GROUND,
            rationale="High emotional intensity calls for validation and grounding before advice.",
            question_allowed=False,
            advice_allowed=False,
            recommended_response_length="short",
            knowledge_topics=("grounding", "emotional validation", "emotional regulation"),
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("giving_unsolicited_advice",),
        )

    if intent == ConversationIntent.VENTING:
        return ResponseStrategy(
            primary_mode=ResponseMode.LISTEN,
            secondary_mode=ResponseMode.REFLECT,
            rationale="User is venting and needs to be heard without unsolicited problem-solving.",
            question_allowed=True,
            advice_allowed=False,
            recommended_response_length="short",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("jumping_to_problem_solve",),
        )

    if intent in {
        ConversationIntent.SEEKING_PROBLEM_SOLVING,
        ConversationIntent.DECISION_SUPPORT,
    }:
        return ResponseStrategy(
            primary_mode=ResponseMode.CLARIFY,
            secondary_mode=ResponseMode.PROBLEM_SOLVE,
            rationale="User requested practical problem-solving or decision support.",
            question_allowed=True,
            advice_allowed=True,
            recommended_response_length="medium",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("making_decisions_for_user",),
        )

    if intent == ConversationIntent.SEEKING_ADVICE:
        return ResponseStrategy(
            primary_mode=ResponseMode.SUPPORT,
            secondary_mode=ResponseMode.PROBLEM_SOLVE,
            rationale="User asked for advice; offer supportive perspective while respecting autonomy.",
            question_allowed=True,
            advice_allowed=True,
            recommended_response_length="medium",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
        )

    if intent in {
        ConversationIntent.GRIEF_SUPPORT,
        ConversationIntent.RELATIONSHIP_SUPPORT,
        ConversationIntent.STRESS_SUPPORT,
        ConversationIntent.SEEKING_EMOTIONAL_SUPPORT,
    }:
        return ResponseStrategy(
            primary_mode=ResponseMode.VALIDATE,
            secondary_mode=ResponseMode.REFLECT,
            rationale=f"Supportive validation and reflection aligned with '{journey_phase}' phase.",
            question_allowed=True,
            advice_allowed=False,
            recommended_response_length="short",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("giving_unsolicited_advice",),
        )

    if intent == ConversationIntent.REFLECTION:
        return ResponseStrategy(
            primary_mode=ResponseMode.GENTLY_EXPLORE,
            secondary_mode=ResponseMode.REFLECT,
            rationale="User is reflecting and open to gentle exploration.",
            question_allowed=True,
            advice_allowed=False,
            recommended_response_length="medium",
            knowledge_topics=("empathic reflection", "person-centered support"),
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
        )

    _ = context  # Reserved for user preference / history tuning in later phases.
    return ResponseStrategy(
        primary_mode=ResponseMode.LISTEN,
        secondary_mode=ResponseMode.CLARIFY,
        rationale="Defaulting to attentive listening and gentle clarification.",
        question_allowed=True,
        advice_allowed=False,
        recommended_response_length="short",
        knowledge_topics=topics,
        avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
    )
