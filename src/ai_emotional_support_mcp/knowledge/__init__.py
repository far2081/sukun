"""Therapeutic knowledge metadata and deterministic retrieval package."""

from ai_emotional_support_mcp.knowledge.catalog import CURATED_KNOWLEDGE_CATALOG
from ai_emotional_support_mcp.knowledge.retrieval import (
    get_knowledge_by_id,
    retrieve_by_approach,
    retrieve_by_language,
    retrieve_by_situation,
    retrieve_by_topic,
    retrieve_knowledge,
)
from ai_emotional_support_mcp.knowledge.schema import (
    KNOWLEDGE_CATALOG,
    KnowledgeResourceMetadata,
)

__all__ = [
    "CURATED_KNOWLEDGE_CATALOG",
    "KNOWLEDGE_CATALOG",
    "KnowledgeResourceMetadata",
    "get_knowledge_by_id",
    "retrieve_by_approach",
    "retrieve_by_language",
    "retrieve_by_situation",
    "retrieve_by_topic",
    "retrieve_knowledge",
]
