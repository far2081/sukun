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
    "exposing_internal_therapy_labels",
    "repeating_i_understand_how_you_feel",
    "generic_motivational_quotes",
    "forcing_exercises_or_advice",
)


def _should_suppress_question(context: ConversationContext | None) -> bool:
    """Avoid sounding like a questionnaire when recent turns already asked/explored."""
    if not context or len(context.recent_response_modes) < 2:
        return False
    last_two = context.recent_response_modes[-2:]
    inquisitive = {ResponseMode.CLARIFY.value, ResponseMode.GENTLY_EXPLORE.value}
    return all(mode in inquisitive for mode in last_two)


def _select_therapeutic_approaches(
    intent: ConversationIntent,
    emotional_context: EmotionalContext,
    journey_phase: str,
) -> tuple[str, str | None, str]:
    """Select internal primary/secondary approaches and immediate patient need."""
    patterns = set(emotional_context.detected_patterns)
    emotion = emotional_context.primary_emotion

    if intent == ConversationIntent.GRIEF_SUPPORT or emotion == "grief":
        return ("grief_support", "emotional_validation", "validation")
    if emotional_context.emotional_intensity == "high" or "emotional_overwhelm" in patterns:
        return ("dbt_informed", "emotional_validation", "grounding")
    if "self_criticism_shame" in patterns or emotion == "shame":
        return ("compassion_focused", "emotional_validation", "validation")
    if "persistent_negative_thinking" in patterns:
        return ("cbt_informed", "empathic_reflection", "reflection")
    if "acceptance_struggle" in patterns:
        return ("act_informed", "person_centered", "reflection")
    if intent == ConversationIntent.RELATIONSHIP_SUPPORT:
        return ("conflict_relationship", "interpersonal", "reflection")
    if intent == ConversationIntent.VENTING:
        return ("active_listening", "empathic_reflection", "listening")
    if intent in {
        ConversationIntent.SEEKING_PROBLEM_SOLVING,
        ConversationIntent.DECISION_SUPPORT,
    }:
        return ("cbt_informed", "person_centered", "guidance")
    if intent == ConversationIntent.SEEKING_ADVICE:
        return ("person_centered", "stress_management", "guidance")
    if intent == ConversationIntent.STRESS_SUPPORT or emotion in {"stressed", "anxious"}:
        return ("stress_management", "emotional_validation", "validation")
    if journey_phase in {"Mental Strength", "Independence"} and intent == ConversationIntent.REFLECTION:
        return ("self_esteem", "person_centered", "reflection")
    if intent == ConversationIntent.REFLECTION:
        return ("empathic_reflection", "person_centered", "reflection")
    return ("person_centered", "active_listening", "listening")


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
            selected_approach="trauma_informed",
            secondary_approach="dbt_informed",
            patient_need="grounding",
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    intent = intent_result.intent
    topics = _topics_for_context(intent, emotional_context.primary_emotion)
    primary_approach, secondary_approach, patient_need = _select_therapeutic_approaches(
        intent=intent,
        emotional_context=emotional_context,
        journey_phase=journey_phase,
    )
    suppress_question = _should_suppress_question(context)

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
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need=patient_need,
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    if intent == ConversationIntent.VENTING:
        matched_text = " ".join(intent_result.matched_signals)
        listen_only = any(
            sig in matched_text
            for sig in (
                "just listen",
                "bas suno",
                "sirf sun lo",
                "don't want advice",
                "mashwara nahi",
                "باس سنو",
                "صرف سن لو",
            )
        )
        return ResponseStrategy(
            primary_mode=ResponseMode.LISTEN,
            secondary_mode=ResponseMode.REFLECT,
            rationale="User is venting and needs to be heard without unsolicited problem-solving.",
            question_allowed=not suppress_question and not listen_only,
            advice_allowed=False,
            recommended_response_length="short",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("jumping_to_problem_solve",),
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need="listening",
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    if intent in {
        ConversationIntent.SEEKING_PROBLEM_SOLVING,
        ConversationIntent.DECISION_SUPPORT,
    }:
        return ResponseStrategy(
            primary_mode=ResponseMode.CLARIFY,
            secondary_mode=ResponseMode.PROBLEM_SOLVE,
            rationale="User requested practical problem-solving or decision support.",
            question_allowed=not suppress_question,
            advice_allowed=True,
            recommended_response_length="medium",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("making_decisions_for_user",),
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need=patient_need,
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    if intent == ConversationIntent.SEEKING_ADVICE:
        return ResponseStrategy(
            primary_mode=ResponseMode.SUPPORT,
            secondary_mode=ResponseMode.PROBLEM_SOLVE,
            rationale="User asked for advice; offer supportive perspective while respecting autonomy.",
            question_allowed=not suppress_question,
            advice_allowed=True,
            recommended_response_length="medium",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need=patient_need,
            allow_silence_or_pause=True,
            expose_approach_labels=False,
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
            question_allowed=not suppress_question,
            advice_allowed=False,
            recommended_response_length="short",
            knowledge_topics=topics,
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS + ("giving_unsolicited_advice",),
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need=patient_need,
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    if intent == ConversationIntent.REFLECTION:
        return ResponseStrategy(
            primary_mode=ResponseMode.GENTLY_EXPLORE if not suppress_question else ResponseMode.REFLECT,
            secondary_mode=ResponseMode.REFLECT,
            rationale="User is reflecting and open to gentle exploration.",
            question_allowed=not suppress_question,
            advice_allowed=False,
            recommended_response_length="medium",
            knowledge_topics=("empathic reflection", "person-centered support"),
            avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
            selected_approach=primary_approach,
            secondary_approach=secondary_approach,
            patient_need=patient_need,
            allow_silence_or_pause=True,
            expose_approach_labels=False,
        )

    return ResponseStrategy(
        primary_mode=ResponseMode.LISTEN,
        secondary_mode=ResponseMode.CLARIFY if not suppress_question else ResponseMode.REFLECT,
        rationale="Defaulting to attentive listening and gentle clarification.",
        question_allowed=not suppress_question,
        advice_allowed=False,
        recommended_response_length="short",
        knowledge_topics=topics,
        avoid_behaviors=_STANDARD_AVOID_BEHAVIORS,
        selected_approach=primary_approach,
        secondary_approach=secondary_approach,
        patient_need=patient_need,
        allow_silence_or_pause=True,
        expose_approach_labels=False,
    )
