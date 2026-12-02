"""Tests for Step 4: Therapeutic Knowledge & Safety Intelligence."""

import asyncio

from ai_emotional_support_mcp.knowledge import (
    CURATED_KNOWLEDGE_CATALOG,
    retrieve_by_approach,
    retrieve_by_language,
    retrieve_by_situation,
    retrieve_by_topic,
)
from ai_emotional_support_mcp.policy.language import (
    EXTENSIBLE_LANGUAGE_CODES,
    is_supported_language,
    normalize_language_code,
)
from ai_emotional_support_mcp.safety import (
    SAFETY_CATEGORY_SPECS,
    SAFETY_PROHIBITIONS,
    SafetyCategory,
    classify_safety_context,
)
from ai_emotional_support_mcp.server import mcp, retrieve_therapeutic_knowledge


def test_knowledge_catalog_loads_all_required_topics() -> None:
    """Verify curated catalog loads and includes all 15 required topics."""
    topics = {item.topic for item in CURATED_KNOWLEDGE_CATALOG}
    required = {
        "active listening",
        "empathic reflection",
        "emotional validation",
        "person-centered support",
        "stress management",
        "grief support",
        "anxiety/stress coping",
        "self-esteem",
        "relationship conflict",
        "boundaries",
        "emotional regulation",
        "grounding",
        "problem-solving",
        "self-compassion",
        "trauma-informed communication",
    }
    assert required.issubset(topics)
    for item in CURATED_KNOWLEDGE_CATALOG:
        assert "not diagnosis" in item.summary.lower() or "not a clinical diagnosis" in item.non_clinical_notice.lower()


def test_knowledge_retrieval_by_topic_approach_and_limit() -> None:
    """Verify deterministic retrieval by topic, approach, situation, and limit."""
    by_topic = retrieve_by_topic("grief")
    assert len(by_topic) == 1
    assert by_topic[0]["id"] == "grief-support"

    by_approach = retrieve_by_approach("CBT-Informed", limit=1)
    assert len(by_approach) == 1

    by_situation = retrieve_by_situation("burnout")
    assert len(by_situation) >= 1

    limited = retrieve_by_language("en", limit=3)
    assert len(limited) == 3


def test_mcp_knowledge_tool_and_resources_and_prompts() -> None:
    """Verify MCP knowledge tool, resources, and Step 4 prompts are registered."""
    result = retrieve_therapeutic_knowledge(topic="grounding", language="ur", limit=2)
    assert result["count"] == 1
    assert result["requested_language"] == "ur"
    item = result["results"][0]
    assert item["id"] == "grounding"
    assert item["language_available"] is False
    assert item["returned_language"] == "en"

    tools = asyncio.run(mcp.list_tools())
    assert "retrieve_therapeutic_knowledge" in {t.name for t in tools}

    resources = asyncio.run(mcp.list_resources())
    resource_uris = {str(r.uri) for r in resources}
    assert {
        "support://knowledge/catalog",
        "support://knowledge/active-listening",
        "support://knowledge/emotional-validation",
    }.issubset(resource_uris)

    prompts = asyncio.run(mcp.list_prompts())
    prompt_names = {p.name for p in prompts}
    assert {
        "knowledge_informed_support",
        "safety_aware_support",
        "grounding_support",
        "grief_support",
        "relationship_support",
        "stress_support",
    }.issubset(prompt_names)


def test_safety_categories_and_escalation_levels() -> None:
    """Verify all 7 safety categories, escalation levels, and prohibitions exist."""
    expected_categories = {
        "NO_SAFETY_CONCERN",
        "EMOTIONAL_DISTRESS",
        "SELF_HARM_CONCERN",
        "SUICIDE_RISK",
        "VIOLENCE_RISK",
        "IMMEDIATE_DANGER",
        "SEVERE_DISORIENTATION",
    }
    assert {c.value for c in SafetyCategory} == expected_categories
    assert set(SAFETY_CATEGORY_SPECS.keys()) == set(SafetyCategory)
    assert len(SAFETY_PROHIBITIONS) >= 6

    for cat in (
        SafetyCategory.SELF_HARM_CONCERN,
        SafetyCategory.SUICIDE_RISK,
        SafetyCategory.VIOLENCE_RISK,
        SafetyCategory.IMMEDIATE_DANGER,
        SafetyCategory.SEVERE_DISORIENTATION,
    ):
        spec = SAFETY_CATEGORY_SPECS[cat]
        assert spec.escalation_level in {"high", "critical"}
        assert spec.human_support_required is True
        assert spec.emergency_support_recommended is True


def test_safety_classification_interface() -> None:
    """Verify conservative safety routing separates high-risk from ordinary distress."""
    distress = classify_safety_context("I feel really stressed and overwhelmed today.")
    assert distress["category"] == "EMOTIONAL_DISTRESS"
    assert distress["is_clinical_assessment"] is False
    assert distress["emergency_support_recommended"] is False

    suicide = classify_safety_context("I want to end my life.")
    assert suicide["category"] == "SUICIDE_RISK"
    assert suicide["escalation_level"] == "critical"
    assert suicide["human_support_required"] is True
    assert suicide["emergency_support_recommended"] is True

    violence = classify_safety_context("I feel like I might hurt someone.")
    assert violence["category"] == "VIOLENCE_RISK"
    assert violence["escalation_level"] == "critical"


def test_language_metadata_and_extensibility() -> None:
    """Verify language normalization and extensibility for Urdu, Roman Urdu, and future languages."""
    assert normalize_language_code("Roman Urdu") == "ur-Latn"
    assert normalize_language_code("Urdu-English") == "ur-en"
    assert is_supported_language("ur") is True
    assert "de" in EXTENSIBLE_LANGUAGE_CODES
    assert "fr" in EXTENSIBLE_LANGUAGE_CODES
