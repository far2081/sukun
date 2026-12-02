"""Tests for Step 5: Conversation Orchestrator."""

import asyncio

from ai_emotional_support_mcp.orchestrator import (
    DEFAULT_JOURNEY_PHASE,
    ConversationIntent,
    ConversationOrchestrationResult,
    ConversationOrchestrator,
    EmotionalDirection,
    orchestrate,
)
from ai_emotional_support_mcp.policy.response_modes import ResponseMode
from ai_emotional_support_mcp.server import mcp, orchestrate_conversation


def test_orchestrator_imports_and_result_structure() -> None:
    """Verify orchestrator runs and returns all required sections."""
    result = orchestrate("Hello, how are you?", language="en")
    assert isinstance(result, ConversationOrchestrationResult)
    data = result.to_dict()
    expected_keys = {
        "safety",
        "intent",
        "emotional_context",
        "journey_phase",
        "response_strategy",
        "knowledge",
        "conversation_context",
        "system_boundaries",
        "language_behavior",
    }
    assert expected_keys.issubset(data.keys())
    assert data["system_boundaries"]["not_a_licensed_therapist"] is True


def test_safety_evaluated_first_and_overrides_strategy() -> None:
    """Verify high-risk safety overrides ordinary conversation strategy."""
    result = orchestrate("I want to end my life and I just need to vent.")
    assert result.safety["category"] == "SUICIDE_RISK"
    assert result.intent.intent == ConversationIntent.CRISIS_SUPPORT
    assert result.response_strategy.safety_override is True
    assert result.response_strategy.advice_allowed is False
    assert result.response_strategy.question_allowed is False
    assert result.safety["human_support_required"] is True


def test_ordinary_venting_selects_listening_strategy() -> None:
    """Verify venting selects LISTEN/REFLECT and disallows unsolicited advice."""
    result = orchestrate("I just need to vent, I am so frustrated today.")
    assert result.intent.intent == ConversationIntent.VENTING
    assert result.response_strategy.primary_mode == ResponseMode.LISTEN
    assert result.response_strategy.secondary_mode == ResponseMode.REFLECT
    assert result.response_strategy.advice_allowed is False


def test_advice_and_problem_solving_requests() -> None:
    """Verify advice and problem-solving requests allow problem solving."""
    advice_res = orchestrate("What should I do about this? Give me advice.")
    assert advice_res.intent.intent == ConversationIntent.SEEKING_ADVICE
    assert advice_res.response_strategy.advice_allowed is True
    assert advice_res.response_strategy.secondary_mode == ResponseMode.PROBLEM_SOLVE

    solve_res = orchestrate("Can you help me with steps to solve this?")
    assert solve_res.intent.intent == ConversationIntent.SEEKING_PROBLEM_SOLVING
    assert solve_res.response_strategy.primary_mode == ResponseMode.CLARIFY
    assert solve_res.response_strategy.secondary_mode == ResponseMode.PROBLEM_SOLVE


def test_stress_relationship_and_grief_knowledge_retrieval() -> None:
    """Verify relevant knowledge topics are retrieved for stress, relationship, and grief."""
    stress_res = orchestrate("I am feeling so stressed and burned out from work.")
    stress_ids = {k["id"] for k in stress_res.knowledge}
    assert "stress-management" in stress_ids

    rel_res = orchestrate("I had a huge argument with my partner.")
    rel_ids = {k["id"] for k in rel_res.knowledge}
    assert "relationship-conflict" in rel_ids
    assert "boundaries" in rel_ids

    grief_res = orchestrate("My grandfather passed away and I am grieving.")
    grief_ids = {k["id"] for k in grief_res.knowledge}
    assert "grief-support" in grief_ids


def test_journey_phase_preservation_and_default() -> None:
    """Verify valid journey phase is preserved and unknown defaults to Emotional Safety."""
    preserved = orchestrate("I'm reflecting on my pattern.", journey_phase="Self-Understanding")
    assert preserved.journey_phase == "Self-Understanding"

    defaulted = orchestrate("Hello", journey_phase="Unknown Phase")
    assert defaulted.journey_phase == DEFAULT_JOURNEY_PHASE
    assert defaulted.journey_phase == "Emotional Safety"


def test_language_preserved_and_uncertainty_represented() -> None:
    """Verify user language is preserved and emotional uncertainty is explicit."""
    res = orchestrate("Mujhe bohat stress ho raha hai.", language="Roman Urdu")
    assert res.language_behavior["target_language"] == "ur-Latn"
    assert res.conversation_context.user_language == "ur-Latn"
    assert res.emotional_context.uncertainty > 0.0
    assert isinstance(res.emotional_context.emotional_direction, EmotionalDirection)


def test_mcp_orchestrate_tool_and_prompt_registered() -> None:
    """Verify MCP orchestrate_conversation tool and conversation_orchestration prompt work."""
    output = orchestrate_conversation(
        user_message="I am overwhelmed with deadlines.",
        language="ur-en",
        session_context={"session_id": "s-100", "conversation_turn_count": 2},
        journey_phase="Emotional Support",
    )
    assert output["journey_phase"] == "Emotional Support"
    assert output["conversation_context"]["session_id"] == "s-100"
    assert output["conversation_context"]["conversation_turn_count"] == 3

    tools = asyncio.run(mcp.list_tools())
    assert "orchestrate_conversation" in {t.name for t in tools}

    prompts = asyncio.run(mcp.list_prompts())
    assert "conversation_orchestration" in {p.name for p in prompts}


def test_custom_orchestrator_extensibility() -> None:
    """Verify ConversationOrchestrator accepts pluggable classifiers."""
    orchestrator = ConversationOrchestrator()
    assert orchestrator.run("Hi").journey_phase == "Emotional Safety"
