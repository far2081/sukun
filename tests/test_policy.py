"""Tests for therapeutic conversation policy, safety, language, and knowledge modules."""

import asyncio

from ai_emotional_support_mcp.knowledge import KNOWLEDGE_CATALOG, KnowledgeResourceMetadata
from ai_emotional_support_mcp.policy import (
    APPROACH_BOUNDARY_NOTE,
    CONVERSATION_RULES,
    CORE_THERAPEUTIC_PHILOSOPHY,
    INITIAL_SUPPORTED_LANGUAGES,
    JOURNEY_PHASES,
    LANGUAGE_BEHAVIOR_RULES,
    RESPONSE_MODE_SPECS,
    SUPPORTED_APPROACHES,
    ResponseMode,
)
from ai_emotional_support_mcp.safety import (
    SAFETY_ESCALATION_PROTOCOL,
    SAFETY_ESCALATION_TRIGGERS,
    SAFETY_PRINCIPLES,
)
from ai_emotional_support_mcp.server import mcp


def test_core_therapeutic_policy_loads() -> None:
    """Verify core therapeutic philosophy and conversation rules load."""
    assert len(CORE_THERAPEUTIC_PHILOSOPHY) >= 14
    assert CONVERSATION_RULES.one_question_at_a_time is True
    assert CONVERSATION_RULES.avoid_promises_of_healing is True


def test_all_response_modes_exist() -> None:
    """Verify all 11 emotional response modes are defined and documented."""
    expected_modes = {
        "LISTEN",
        "REFLECT",
        "VALIDATE",
        "CLARIFY",
        "GENTLY_EXPLORE",
        "SUPPORT",
        "COPING",
        "PROBLEM_SOLVE",
        "GROUND",
        "SUMMARIZE",
        "CLOSE",
    }
    assert {m.value for m in ResponseMode} == expected_modes
    assert set(RESPONSE_MODE_SPECS.keys()) == set(ResponseMode)


def test_journey_phases_exist() -> None:
    """Verify Support -> Strength -> Independence 5 phases exist."""
    assert len(JOURNEY_PHASES) == 5
    assert [p.name for p in JOURNEY_PHASES] == [
        "Emotional Safety",
        "Emotional Support",
        "Self-Understanding",
        "Mental Strength",
        "Independence",
    ]


def test_therapy_approaches_registered() -> None:
    """Verify all 14 supportive therapy approaches and boundary note exist."""
    assert len(SUPPORTED_APPROACHES) == 14
    assert "must not diagnose" in APPROACH_BOUNDARY_NOTE


def test_safety_boundaries_present() -> None:
    """Verify safety principles and escalation triggers are present."""
    assert "not a licensed therapist" in SAFETY_PRINCIPLES
    assert len(SAFETY_ESCALATION_TRIGGERS) == 5
    assert "suicidal_intent" in SAFETY_ESCALATION_TRIGGERS
    assert len(SAFETY_ESCALATION_PROTOCOL) >= 3


def test_language_behavior_configuration_exists() -> None:
    """Verify language-neutral rules and initial languages are configured."""
    assert len(LANGUAGE_BEHAVIOR_RULES) >= 5
    codes = {lang.code for lang in INITIAL_SUPPORTED_LANGUAGES}
    assert {"en", "ur", "ur-Latn", "ur-en"}.issubset(codes)


def test_knowledge_metadata_schema() -> None:
    """Verify knowledge catalog and metadata schema exist without copyrighted content."""
    assert isinstance(KNOWLEDGE_CATALOG, list)
    sample = KnowledgeResourceMetadata(
        title="Sample Open Guide",
        author_or_organization="WHO",
        topic="Stress",
        approach="Stress Management",
        source_url="https://example.org",
        license="CC-BY-4.0",
        summary="Open stress management guide.",
        evidence_level="high",
        applicable_situations=("stress",),
    )
    assert sample.license == "CC-BY-4.0"


def test_policy_mcp_resources_registered() -> None:
    """Verify new policy resources are exposed on the MCP server."""
    resources = asyncio.run(mcp.list_resources())
    uris = {str(r.uri) for r in resources}
    expected = {
        "support://policy/journey",
        "support://policy/response-modes",
        "support://policy/language",
        "support://safety/escalation",
    }
    assert expected.issubset(uris)
