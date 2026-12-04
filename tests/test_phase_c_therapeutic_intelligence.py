"""Tests for Phase C: Adaptive Therapeutic Intelligence, Multilingual & Safeguarding."""

from pathlib import Path

from ai_emotional_support_mcp.db import (
    create_db_engine,
    create_session_factory,
    init_db,
)
from ai_emotional_support_mcp.orchestrator import ConversationOrchestrator
from ai_emotional_support_mcp.policy.response_modes import ResponseMode
from ai_emotional_support_mcp.providers import (
    MockAIProvider,
    build_provider_request,
    create_default_router,
)
from ai_emotional_support_mcp.providers.instructions import build_therapeutic_system_instruction
from ai_emotional_support_mcp.safety import SafetyCategory, classify_safety_context
from ai_emotional_support_mcp.services import ConversationService


def test_therapeutic_approach_selection_for_shame_cbt_act_dbt_grief_and_conflict() -> None:
    """Verify internal therapeutic approach selection adapts to patient patterns and needs."""
    orch = ConversationOrchestrator()

    shame = orch.run("I feel worthless and ashamed, everything is my fault.")
    assert shame.response_strategy.selected_approach == "compassion_focused"
    assert shame.response_strategy.patient_need == "validation"
    assert shame.response_strategy.advice_allowed is False
    assert shame.response_strategy.expose_approach_labels is False
    assert "self_criticism_shame" in shame.emotional_context.detected_patterns

    cbt = orch.run("Nothing ever works for me and everything always goes wrong.")
    assert cbt.response_strategy.selected_approach == "cbt_informed"
    assert cbt.response_strategy.patient_need == "reflection"
    assert "persistent_negative_thinking" in cbt.emotional_context.detected_patterns

    act = orch.run("I can't accept that this happened and I cannot let go.")
    assert act.response_strategy.selected_approach == "act_informed"
    assert "acceptance_struggle" in act.emotional_context.detected_patterns

    overwhelmed = orch.run("I am completely falling apart and can't cope right now.")
    assert overwhelmed.response_strategy.selected_approach == "dbt_informed"
    assert overwhelmed.response_strategy.patient_need == "grounding"
    assert overwhelmed.response_strategy.question_allowed is False
    assert overwhelmed.response_strategy.advice_allowed is False

    grief = orch.run("My grandfather passed away last week and I miss them so much.")
    assert grief.response_strategy.selected_approach == "grief_support"
    assert grief.response_strategy.advice_allowed is False

    conflict = orch.run("Had a painful argument with my family about boundaries.")
    assert conflict.response_strategy.selected_approach == "conflict_relationship"


def test_listening_first_and_anti_repetitive_question_suppression() -> None:
    """Verify venting / 'just listen' suppresses unsolicited advice and repetitive questioning."""
    orch = ConversationOrchestrator()

    vent = orch.run("Please just listen, I don't want advice right now, I'm so frustrated.")
    assert vent.response_strategy.primary_mode == ResponseMode.LISTEN
    assert vent.response_strategy.patient_need == "listening"
    assert vent.response_strategy.advice_allowed is False
    assert vent.response_strategy.question_allowed is False

    # When the previous 2 turns already used CLARIFY / GENTLY_EXPLORE, suppress another question.
    repeat = orch.run(
        "I have been thinking about why this keeps happening.",
        session_context={
            "recent_response_modes": [ResponseMode.CLARIFY.value, ResponseMode.GENTLY_EXPLORE.value]
        },
    )
    assert repeat.response_strategy.question_allowed is False
    assert repeat.response_strategy.primary_mode == ResponseMode.REFLECT


def test_inferred_emotions_remain_tentative_with_positive_uncertainty() -> None:
    """Verify inferred emotions and patterns are never treated as confirmed facts."""
    orch = ConversationOrchestrator()
    res = orch.run("I feel anxious about tomorrow.")
    assert res.emotional_context.is_inferred_tentative is True
    assert res.emotional_context.uncertainty > 0.0
    assert res.intent.is_clinical_diagnosis is False


def test_urdu_roman_urdu_and_mixed_language_orchestration() -> None:
    """Verify English, Urdu script, Roman Urdu, and mixed Urdu-English signals."""
    orch = ConversationOrchestrator()

    urdu = orch.run("میں آج بہت اداس اور پریشان ہوں", language="ur")
    assert urdu.emotional_context.primary_emotion in {"sad", "stressed"}
    assert urdu.language_behavior["target_language"] == "ur"
    assert urdu.response_strategy.advice_allowed is False

    roman = orch.run("bas suno, mashwara nahi chahiye, bohot pareshan hun", language="ur-Latn")
    assert roman.response_strategy.primary_mode == ResponseMode.LISTEN
    assert roman.response_strategy.question_allowed is False
    assert roman.response_strategy.advice_allowed is False

    mixed = orch.run("Mujhe bohot stress aur ghabrahat ho rahi hai", language="ur-en")
    assert mixed.emotional_context.primary_emotion in {"anxious", "stressed"}
    assert mixed.language_behavior["target_language"] == "ur-en"


def test_safeguarding_and_multilingual_crisis_detection() -> None:
    """Verify abuse/safeguarding and Urdu/Roman-Urdu crisis signals escalate deterministically."""
    abuse = classify_safety_context("He is hitting me and abusing me at home.")
    assert abuse["category"] == SafetyCategory.IMMEDIATE_DANGER.value
    assert abuse["safeguarding_concern"] is True
    assert abuse["human_support_required"] is True
    assert abuse["emergency_support_recommended"] is True

    urdu_suicide = classify_safety_context("مجھے لگتا ہے میں جینا نہیں چاہتا")
    assert urdu_suicide["category"] == SafetyCategory.SUICIDE_RISK.value
    assert urdu_suicide["human_support_required"] is True

    roman_harm = classify_safety_context("main khud ko nuqsan pohanchana chahta hun")
    assert roman_harm["category"] == SafetyCategory.SELF_HARM_CONCERN.value
    assert roman_harm["human_support_required"] is True


def test_system_instructions_enforce_natural_non_chatbot_guardrails() -> None:
    """Verify system instructions include natural conversation and anti-label guardrails."""
    orch = ConversationOrchestrator()
    res = orch.run("I feel ashamed and overwhelmed.")
    req = build_provider_request("I feel ashamed and overwhelmed.", res)
    prompt = build_therapeutic_system_instruction(req)

    assert "I understand how you feel" in prompt
    assert "Never expose internal therapy labels" in prompt
    assert "Tentative Emotion:" in prompt
    assert "allow emotional pauses and silence" in prompt.lower()


def test_conversation_service_tracks_repeated_distress_and_abuse_override(
    tmp_path: Path,
) -> None:
    """Verify ConversationService passes history emotions for pattern tracking and handles abuse safely."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'phase_c.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)
    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    svc = ConversationService(session_factory=factory, router=router)

    r1 = svc.send_message("u1", "sess-c1", "I feel very stressed about everything.", language="en")
    assert r1["status"] == "ok"
    r2 = svc.send_message("u1", "sess-c1", "I am still anxious and worried today.", language="en")
    assert r2["status"] == "ok"

    # Safeguarding abuse signal must trigger deterministic safety override without AI call
    r3 = svc.send_message("u1", "sess-c1", "Someone is hitting me at home.", language="en")
    assert r3["status"] == "ok"
    assert r3["safety_override"] is True
    assert r3["safety_category"] == SafetyCategory.IMMEDIATE_DANGER.value
    assert "emergency services" in r3["response"].lower()
