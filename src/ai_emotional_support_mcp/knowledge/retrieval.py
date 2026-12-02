"""Deterministic local retrieval for curated therapeutic knowledge."""

from typing import Any

from ai_emotional_support_mcp.knowledge.catalog import CURATED_KNOWLEDGE_CATALOG
from ai_emotional_support_mcp.knowledge.schema import KnowledgeResourceMetadata
from ai_emotional_support_mcp.policy.language import normalize_language_code


def _format_result(
    item: KnowledgeResourceMetadata,
    requested_language: str,
) -> dict[str, Any]:
    """Format a knowledge item with language availability metadata."""
    normalized_req = normalize_language_code(requested_language)
    lang_available = item.language == normalized_req
    result = item.to_dict()
    result["requested_language"] = normalized_req
    result["returned_language"] = item.language
    result["language_available"] = lang_available
    if not lang_available:
        result["language_note"] = (
            "Canonical knowledge metadata returned; no automatic machine translation applied."
        )
    return result


def retrieve_by_topic(
    topic: str,
    language: str = "en",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve knowledge resources matching a topic substring."""
    query = topic.strip().lower()
    if not query or limit <= 0:
        return []
    matches = [
        _format_result(item, language)
        for item in CURATED_KNOWLEDGE_CATALOG
        if query in item.topic.lower() or query in item.id.lower()
    ]
    return matches[:limit]


def retrieve_by_approach(
    approach: str,
    language: str = "en",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve knowledge resources matching a therapeutic approach."""
    query = approach.strip().lower()
    if not query or limit <= 0:
        return []
    matches = [
        _format_result(item, language)
        for item in CURATED_KNOWLEDGE_CATALOG
        if query in item.approach.lower()
    ]
    return matches[:limit]


def retrieve_by_situation(
    situation: str,
    language: str = "en",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Retrieve knowledge resources matching an applicable situation."""
    query = situation.strip().lower()
    if not query or limit <= 0:
        return []
    matches = [
        _format_result(item, language)
        for item in CURATED_KNOWLEDGE_CATALOG
        if any(query in s.lower() for s in item.applicable_situations)
    ]
    return matches[:limit]


def retrieve_by_language(
    language: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Retrieve knowledge resources with language availability metadata."""
    if limit <= 0:
        return []
    normalized = normalize_language_code(language)
    exact = [
        _format_result(item, normalized)
        for item in CURATED_KNOWLEDGE_CATALOG
        if item.language == normalized
    ]
    if exact:
        return exact[:limit]
    return [_format_result(item, normalized) for item in CURATED_KNOWLEDGE_CATALOG[:limit]]


def get_knowledge_by_id(
    resource_id: str,
    language: str = "en",
) -> dict[str, Any] | None:
    """Retrieve a single knowledge resource by its ID."""
    target = resource_id.strip().lower()
    for item in CURATED_KNOWLEDGE_CATALOG:
        if item.id.lower() == target:
            return _format_result(item, language)
    return None


def retrieve_knowledge(
    topic: str | None = None,
    approach: str | None = None,
    situation: str | None = None,
    language: str = "en",
    limit: int = 5,
) -> dict[str, Any]:
    """Retrieve structured knowledge resources using optional combined filters."""
    safe_limit = max(1, min(limit, len(CURATED_KNOWLEDGE_CATALOG)))
    normalized_lang = normalize_language_code(language)

    filtered: list[KnowledgeResourceMetadata] = []
    for item in CURATED_KNOWLEDGE_CATALOG:
        if topic and topic.strip().lower() not in item.topic.lower() and topic.strip().lower() not in item.id.lower():
            continue
        if approach and approach.strip().lower() not in item.approach.lower():
            continue
        if situation and not any(situation.strip().lower() in s.lower() for s in item.applicable_situations):
            continue
        filtered.append(item)

    results = [_format_result(item, normalized_lang) for item in filtered[:safe_limit]]
    return {
        "requested_language": normalized_lang,
        "count": len(results),
        "results": results,
    }
