"""Metadata schema for legally available/open therapeutic knowledge resources."""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class KnowledgeResourceMetadata:
    """Metadata describing an open or appropriately licensed therapeutic resource."""

    title: str
    author_or_organization: str
    topic: str
    approach: str
    source_url: str
    license: str
    summary: str
    evidence_level: str
    applicable_situations: tuple[str, ...]
    id: str = ""
    language: str = "en"
    content_type: str = "supportive_guidance_summary"
    non_clinical_notice: str = (
        "Supportive guidance only; not a clinical diagnosis or medical treatment."
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert metadata to a JSON-serializable dictionary."""
        return asdict(self)


# Placeholder list preserved for backward compatibility; curated entries live in catalog.py.
KNOWLEDGE_CATALOG: list[KnowledgeResourceMetadata] = []
