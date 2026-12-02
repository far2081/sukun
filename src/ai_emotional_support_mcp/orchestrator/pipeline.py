"""Central conversation orchestration pipeline."""

from typing import Any

from ai_emotional_support_mcp.knowledge.retrieval import retrieve_knowledge
from ai_emotional_support_mcp.orchestrator.emotion import assess_emotional_context
from ai_emotional_support_mcp.orchestrator.intent import classify_intent
from ai_emotional_support_mcp.orchestrator.models import (
    ConversationContext,
    ConversationOrchestrationResult,
    EmotionClassifierProtocol,
    IntentClassifierProtocol,
    KnowledgeRetrieverProtocol,
    SafetyClassifierProtocol,
)
from ai_emotional_support_mcp.orchestrator.strategy import select_response_strategy
from ai_emotional_support_mcp.policy.journey import JOURNEY_PHASES
from ai_emotional_support_mcp.policy.language import (
    LANGUAGE_BEHAVIOR_RULES,
    normalize_language_code,
)
from ai_emotional_support_mcp.policy.philosophy import CONVERSATION_RULES
from ai_emotional_support_mcp.safety import SAFETY_PRINCIPLES, classify_safety_context

_VALID_PHASE_NAMES: set[str] = {phase.name for phase in JOURNEY_PHASES}
DEFAULT_JOURNEY_PHASE = "Emotional Safety"


def _resolve_journey_phase(journey_phase: str | None) -> str:
    """Return a valid journey phase, defaulting safely to Emotional Safety."""
    if journey_phase and journey_phase.strip() in _VALID_PHASE_NAMES:
        return journey_phase.strip()
    return DEFAULT_JOURNEY_PHASE


class ConversationOrchestrator:
    """Modular, non-AI orchestration pipeline with replaceable components."""

    def __init__(
        self,
        safety_classifier: SafetyClassifierProtocol = classify_safety_context,
        intent_classifier: IntentClassifierProtocol = classify_intent,
        emotion_classifier: EmotionClassifierProtocol = assess_emotional_context,
        knowledge_retriever: KnowledgeRetrieverProtocol = retrieve_knowledge,
    ) -> None:
        self._safety_classifier = safety_classifier
        self._intent_classifier = intent_classifier
        self._emotion_classifier = emotion_classifier
        self._knowledge_retriever = knowledge_retriever

    def run(
        self,
        user_message: str,
        language: str = "en",
        session_context: dict[str, Any] | None = None,
        journey_phase: str | None = None,
    ) -> ConversationOrchestrationResult:
        """Execute the full safety-first orchestration pipeline."""
        normalized_lang = normalize_language_code(language)
        resolved_phase = _resolve_journey_phase(
            journey_phase or (session_context or {}).get("journey_phase")
        )
        ctx = ConversationContext(
            session_id=str((session_context or {}).get("session_id", "default")),
            user_language=normalized_lang,
            journey_phase=resolved_phase,
            recent_intent=(session_context or {}).get("recent_intent"),
            recent_emotions=tuple((session_context or {}).get("recent_emotions", ())),
            recent_response_modes=tuple((session_context or {}).get("recent_response_modes", ())),
            user_preference=str((session_context or {}).get("user_preference", "")),
            conversation_turn_count=int((session_context or {}).get("conversation_turn_count", 0)),
            safety_status=str((session_context or {}).get("safety_status", "NO_SAFETY_CONCERN")),
        )

        # 1. Safety first
        safety_result = self._safety_classifier(user_message, session_context)

        # 2. Conversation intent
        intent_result = self._intent_classifier(user_message, safety_result, ctx)

        # 3. Emotional context
        emotional_context = self._emotion_classifier(user_message, ctx)

        # 4 & 5. Journey phase + Response strategy
        strategy = select_response_strategy(
            safety_result=safety_result,
            intent_result=intent_result,
            emotional_context=emotional_context,
            journey_phase=resolved_phase,
            context=ctx,
        )

        # 6. Therapeutic knowledge retrieval (concise references)
        retrieved_items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for topic in strategy.knowledge_topics[:3]:
            res = self._knowledge_retriever(topic=topic, language=normalized_lang, limit=1)
            for item in res.get("results", []):
                item_id = str(item.get("id", ""))
                if item_id and item_id not in seen_ids:
                    seen_ids.add(item_id)
                    retrieved_items.append(item)

        # 7. Updated lightweight conversation context
        updated_context = ConversationContext(
            session_id=ctx.session_id,
            user_language=normalized_lang,
            journey_phase=resolved_phase,
            recent_intent=intent_result.intent.value,
            recent_emotions=(ctx.recent_emotions + (emotional_context.primary_emotion,))[-5:],
            recent_response_modes=(ctx.recent_response_modes + (strategy.primary_mode.value,))[-5:],
            user_preference=ctx.user_preference,
            conversation_turn_count=ctx.conversation_turn_count + 1,
            safety_status=str(safety_result["category"]),
        )

        return ConversationOrchestrationResult(
            safety=safety_result,
            intent=intent_result,
            emotional_context=emotional_context,
            journey_phase=resolved_phase,
            response_strategy=strategy,
            knowledge=retrieved_items,
            conversation_context=updated_context,
            system_boundaries={
                "not_a_licensed_therapist": True,
                "no_medical_diagnosis": True,
                "no_medication_advice": True,
                "one_question_at_a_time": CONVERSATION_RULES.one_question_at_a_time,
                "safety_principles": SAFETY_PRINCIPLES,
            },
            language_behavior={
                "target_language": normalized_lang,
                "rules": list(LANGUAGE_BEHAVIOR_RULES),
            },
        )


_DEFAULT_ORCHESTRATOR = ConversationOrchestrator()


def orchestrate(
    user_message: str,
    language: str = "en",
    session_context: dict[str, Any] | None = None,
    journey_phase: str | None = None,
) -> ConversationOrchestrationResult:
    """Convenience function using the default ConversationOrchestrator."""
    return _DEFAULT_ORCHESTRATOR.run(
        user_message=user_message,
        language=language,
        session_context=session_context,
        journey_phase=journey_phase,
    )
