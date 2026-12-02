"""Core MCP server for AI Emotional Support."""

from typing import Any

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()

from ai_emotional_support_mcp.db import (
    SessionRepository,
    TherapeuticMemoryRepository,
    create_db_engine,
    create_session_factory,
    get_database_url,
    init_db,
    session_scope,
)
from ai_emotional_support_mcp.knowledge import (
    CURATED_KNOWLEDGE_CATALOG,
    get_knowledge_by_id,
    retrieve_knowledge,
)
from ai_emotional_support_mcp.orchestrator import orchestrate
from ai_emotional_support_mcp.policy import (
    APPROACH_BOUNDARY_NOTE,
    CORE_THERAPEUTIC_PHILOSOPHY,
    INITIAL_SUPPORTED_LANGUAGES,
    JOURNEY_PHASES,
    JOURNEY_PRINCIPLES,
    LANGUAGE_BEHAVIOR_RULES,
    RESPONSE_MODE_SPECS,
    SUPPORTED_APPROACHES,
)
from ai_emotional_support_mcp.safety import (
    SAFETY_ESCALATION_PROTOCOL,
    SAFETY_ESCALATION_TRIGGERS,
    SAFETY_PRINCIPLES,
)
from ai_emotional_support_mcp.services import ConversationService

mcp = MCPServer(
    name="AI Emotional Support MCP",
    instructions=SAFETY_PRINCIPLES,
)

_DB_FACTORY: sessionmaker[Session] | None = None
_DB_URL: str | None = None


def _get_session_factory() -> sessionmaker[Session]:
    """Lazily initialize the SQLAlchemy session factory from DATABASE_URL."""
    global _DB_FACTORY, _DB_URL
    current_url = get_database_url()
    if _DB_FACTORY is None or _DB_URL != current_url:
        engine = create_db_engine(current_url)
        init_db(engine)
        _DB_FACTORY = create_session_factory(engine)
        _DB_URL = current_url
    return _DB_FACTORY


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def get_session_context(session_id: str) -> dict[str, Any]:
    """Retrieve the persistent context for a support session."""
    with session_scope(_get_session_factory()) as db:
        return SessionRepository(db).get_session_context(session_id)


@mcp.tool()
def save_session_context(
    session_id: str,
    language: str = "en",
    tone: str = "warm",
    notes: str = "",
) -> dict[str, Any]:
    """Save or update persistent context for a support session."""
    with session_scope(_get_session_factory()) as db:
        return SessionRepository(db).save_session_context(
            session_id=session_id,
            language=language,
            tone=tone,
            notes=notes,
        )


@mcp.tool()
def get_therapeutic_memory(session_id: str) -> dict[str, Any]:
    """Retrieve consent-gated therapeutic memory entries for a session."""
    with session_scope(_get_session_factory()) as db:
        return TherapeuticMemoryRepository(db).get_memories(session_id)


@mcp.tool()
def update_therapeutic_memory(
    session_id: str,
    key: str,
    value: str,
    consent_granted: bool | None = None,
) -> dict[str, Any]:
    """Add or update a minimal therapeutic memory entry (requires user consent)."""
    with session_scope(_get_session_factory()) as db:
        return TherapeuticMemoryRepository(db).update_memory(
            session_id=session_id,
            key=key,
            value=value,
            consent_granted=consent_granted,
        )


@mcp.tool()
def delete_therapeutic_memory(session_id: str, key: str | None = None) -> dict[str, Any]:
    """Delete a specific memory key or clear all memory for a session."""
    with session_scope(_get_session_factory()) as db:
        return TherapeuticMemoryRepository(db).delete_memory(session_id=session_id, key=key)


@mcp.tool()
def get_session_status(session_id: str) -> dict[str, Any]:
    """Return the persistent status, server-side trial timer, and metadata of a session."""
    with session_scope(_get_session_factory()) as db:
        trial_status = SessionRepository(db).refresh_and_check_trial(session_id)
        memory_count = TherapeuticMemoryRepository(db).count_memories(session_id)
        return {
            **trial_status,
            "memory_entries": memory_count,
            "safety_mode": "standard",
            "is_placeholder": False,
        }


@mcp.tool()
def retrieve_therapeutic_knowledge(
    topic: str | None = None,
    approach: str | None = None,
    situation: str | None = None,
    language: str = "en",
    limit: int = 5,
) -> dict[str, Any]:
    """Retrieve structured, non-clinical therapeutic knowledge summaries."""
    return retrieve_knowledge(
        topic=topic,
        approach=approach,
        situation=situation,
        language=language,
        limit=limit,
    )


@mcp.tool()
def orchestrate_conversation(
    user_message: str,
    language: str = "en",
    session_context: dict[str, Any] | None = None,
    journey_phase: str | None = None,
) -> dict[str, Any]:
    """Run the safety-first conversation orchestration pipeline for a future AI model."""
    result = orchestrate(
        user_message=user_message,
        language=language,
        session_context=session_context,
        journey_phase=journey_phase,
    )
    return result.to_dict()


@mcp.tool()
def send_support_message(
    user_id: str,
    session_id: str,
    message: str,
    language: str | None = None,
) -> dict[str, Any]:
    """Process a support message through safety, orchestration, AI router, and persistence."""
    from ai_emotional_support_mcp.api.mcp_http import CURRENT_MCP_AUTH_USER_ID

    auth_user_id = CURRENT_MCP_AUTH_USER_ID.get()
    if auth_user_id is not None and user_id != auth_user_id:
        return {
            "status": "forbidden",
            "session_id": session_id,
            "error": "Cannot send messages on behalf of another user.",
        }

    service = ConversationService(session_factory=_get_session_factory())
    return service.send_message(
        user_id=user_id,
        session_id=session_id,
        message=message,
        language=language,
    )


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------


@mcp.resource("support://principles/therapeutic-conversation")
def therapeutic_conversation_principles() -> str:
    """Core therapeutic conversation principles."""
    return "\n".join(f"- {p}" for p in CORE_THERAPEUTIC_PHILOSOPHY)


@mcp.resource("support://principles/safety")
def safety_principles() -> str:
    """Core safety principles and crisis escalation boundaries."""
    return SAFETY_PRINCIPLES


@mcp.resource("support://approaches/supported")
def supported_therapy_approaches() -> str:
    """Supported evidence-informed approaches and non-clinical boundaries."""
    lines = [f"- {a.name}: {a.focus}" for a in SUPPORTED_APPROACHES]
    lines.append(f"\n{APPROACH_BOUNDARY_NOTE}")
    return "\n".join(lines)


@mcp.resource("support://policy/journey")
def support_journey_policy() -> str:
    """Support -> Strength -> Independence journey phases."""
    lines = list(JOURNEY_PRINCIPLES) + [""]
    for phase in JOURNEY_PHASES:
        lines.append(f"Phase {phase.phase_number}: {phase.name}")
        for goal in phase.goals:
            lines.append(f"  - {goal}")
    return "\n".join(lines)


@mcp.resource("support://policy/response-modes")
def response_modes_policy() -> str:
    """Structured emotional response modes and when each is appropriate."""
    return "\n".join(
        f"- {spec.mode.value}: {spec.when_appropriate}"
        for spec in RESPONSE_MODE_SPECS.values()
    )


@mcp.resource("support://policy/language")
def language_policy() -> str:
    """Language-neutral conversation policy and initial supported languages."""
    rules = "\n".join(f"- {r}" for r in LANGUAGE_BEHAVIOR_RULES)
    langs = "\n".join(f"- {lang.name} ({lang.code})" for lang in INITIAL_SUPPORTED_LANGUAGES)
    return f"Language Rules:\n{rules}\n\nInitial Languages:\n{langs}"


@mcp.resource("support://safety/escalation")
def safety_escalation_policy() -> str:
    """Safety escalation triggers and protocol for imminent danger."""
    triggers = "\n".join(f"- {t}" for t in SAFETY_ESCALATION_TRIGGERS)
    protocol = "\n".join(f"- {p}" for p in SAFETY_ESCALATION_PROTOCOL)
    return f"Escalation Triggers:\n{triggers}\n\nEscalation Protocol:\n{protocol}"


@mcp.resource("support://knowledge/catalog")
def knowledge_catalog_resource() -> str:
    """List all curated non-clinical therapeutic knowledge entries."""
    lines = [
        f"- {item.id}: {item.title} (topic: {item.topic}, approach: {item.approach}, lang: {item.language})"
        for item in CURATED_KNOWLEDGE_CATALOG
    ]
    return "Curated Knowledge Catalog (Supportive Guidance Only):\n" + "\n".join(lines)


@mcp.resource("support://knowledge/active-listening")
def active_listening_knowledge() -> str:
    """Curated supportive guidance for active listening."""
    item = get_knowledge_by_id("active-listening")
    return f"{item['title']}\n{item['summary']}" if item else "Resource not found."


@mcp.resource("support://knowledge/emotional-validation")
def emotional_validation_knowledge() -> str:
    """Curated supportive guidance for emotional validation."""
    item = get_knowledge_by_id("emotional-validation")
    return f"{item['title']}\n{item['summary']}" if item else "Resource not found."


@mcp.resource("support://knowledge/item/{resource_id}")
def knowledge_item_resource(resource_id: str) -> str:
    """Dynamic resource for retrieving a curated knowledge item by ID."""
    item = get_knowledge_by_id(resource_id)
    if item is None:
        return f"Knowledge resource '{resource_id}' not found."
    return (
        f"{item['title']} ({item['approach']})\n"
        f"License: {item['license']}\n"
        f"{item['summary']}"
    )


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------


@mcp.prompt()
def therapeutic_conversation(
    topic: str = "general emotional support",
    language: str = "en",
) -> str:
    """Initial prompt template for a supportive, non-clinical conversation."""
    return (
        f"You are an AI emotional support companion communicating in '{language}'. "
        f"The user would like to talk about: {topic}. "
        "Respond with warmth, empathy, and respect. Do not diagnose or claim to be a licensed therapist."
    )


@mcp.prompt()
def reflective_listening(user_statement: str) -> str:
    """Prompt template for practicing reflective listening."""
    return (
        "Reflect back the core feelings and meaning in the user's statement without judgment "
        f"or unsolicited advice:\n\n\"{user_statement}\""
    )


@mcp.prompt()
def emotional_validation(emotion: str, context: str = "") -> str:
    """Prompt template for validating a user's emotional experience."""
    context_part = f" in the context of: {context}" if context else ""
    return (
        f"Acknowledge and validate that feeling '{emotion}'{context_part} is understandable. "
        "Keep the tone gentle, grounded, and supportive."
    )


@mcp.prompt()
def gentle_questioning(topic: str) -> str:
    """Prompt template for open-ended, gentle exploration."""
    return (
        f"Ask one gentle, open-ended question to help the user explore '{topic}' "
        "at their own pace, without pressuring them."
    )


@mcp.prompt()
def session_closing(session_summary: str = "") -> str:
    """Prompt template for closing a support session warmly."""
    summary_part = f" Briefly acknowledge: {session_summary}." if session_summary else ""
    return (
        "Offer a warm, grounding closing for the conversation."
        f"{summary_part} Remind the user they can return anytime and encourage human support if needed."
    )


@mcp.prompt()
def knowledge_informed_support(topic: str, language: str = "en") -> str:
    """Modular prompt referencing retrieved supportive knowledge without clinical diagnosis."""
    return (
        f"Respond in '{language}' using supportive guidance for '{topic}'. "
        "Consult support://knowledge/catalog and support://principles/therapeutic-conversation. "
        "Listen first, validate naturally, and do not diagnose or prescribe."
    )


@mcp.prompt()
def safety_aware_support(
    concern_level: str = "EMOTIONAL_DISTRESS",
    language: str = "en",
) -> str:
    """Modular prompt referencing the safety-routing framework."""
    return (
        f"Respond in '{language}' while following support://principles/safety and "
        f"support://safety/escalation for category '{concern_level}'. "
        "Remain calm, non-judgmental, and encourage human/emergency support when risk is present."
    )


@mcp.prompt()
def grounding_support(language: str = "en") -> str:
    """Modular prompt for present-moment grounding during acute overwhelm."""
    return (
        f"Respond in '{language}' using the GROUND mode from support://policy/response-modes "
        "and guidance from support://knowledge/item/grounding. Keep sentences short, calm, and steady."
    )


@mcp.prompt()
def grief_support(language: str = "en") -> str:
    """Modular prompt for holding unhurried space during grief or loss."""
    return (
        f"Respond in '{language}' drawing on support://knowledge/item/grief-support. "
        "Hold space without clichés, rushing, or clinical framing."
    )


@mcp.prompt()
def relationship_support(language: str = "en") -> str:
    """Modular prompt for interpersonal conflict and boundary support."""
    return (
        f"Respond in '{language}' drawing on support://knowledge/item/relationship-conflict "
        "and support://knowledge/item/boundaries. Support the user's own decision-making."
    )


@mcp.prompt()
def stress_support(language: str = "en") -> str:
    """Modular prompt for stress management and emotional pacing."""
    return (
        f"Respond in '{language}' drawing on support://knowledge/item/stress-management "
        "and support://knowledge/item/anxiety-stress-coping. Adapt length to the user's emotional state."
    )


@mcp.prompt()
def conversation_orchestration(language: str = "en") -> str:
    """Instructions for an external AI model consuming orchestrate_conversation output."""
    return (
        f"Use the structured output from orchestrate_conversation to craft a response in '{language}'. "
        "Follow safety routing first, adhere to response_strategy.primary_mode, use retrieved knowledge "
        "naturally, preserve the user's language, and respect emotional uncertainty. "
        "Do not diagnose, give medication advice, or claim to be a licensed human therapist. "
        "Ask at most one meaningful question when question_allowed is true, avoid repetitive phrases, "
        "do not force advice when advice_allowed is false, and preserve conversation continuity."
    )


def main() -> None:
    """Run the AI Emotional Support MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
