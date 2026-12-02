"""Basic tests for the AI Emotional Support MCP server."""

import asyncio

from ai_emotional_support_mcp import __version__
from ai_emotional_support_mcp.server import (
    delete_therapeutic_memory,
    get_session_context,
    get_session_status,
    get_therapeutic_memory,
    mcp,
    save_session_context,
    update_therapeutic_memory,
)


def test_package_imports_and_server_initializes() -> None:
    """Verify package version and MCP server initialization."""
    assert __version__ == "0.1.0"
    assert mcp.name == "AI Emotional Support MCP"
    assert mcp.instructions is not None
    assert "not a licensed therapist" in mcp.instructions


def test_tools_registered() -> None:
    """Verify all expected placeholder tools are registered."""
    tools = asyncio.run(mcp.list_tools())
    tool_names = {t.name for t in tools}
    expected = {
        "get_session_context",
        "save_session_context",
        "get_therapeutic_memory",
        "update_therapeutic_memory",
        "delete_therapeutic_memory",
        "get_session_status",
    }
    assert expected.issubset(tool_names)


def test_resources_registered() -> None:
    """Verify all expected placeholder resources are registered."""
    resources = asyncio.run(mcp.list_resources())
    resource_uris = {str(r.uri) for r in resources}
    expected = {
        "support://principles/therapeutic-conversation",
        "support://principles/safety",
        "support://approaches/supported",
    }
    assert expected.issubset(resource_uris)


def test_prompts_registered() -> None:
    """Verify all expected initial prompts are registered."""
    prompts = asyncio.run(mcp.list_prompts())
    prompt_names = {p.name for p in prompts}
    expected = {
        "therapeutic_conversation",
        "reflective_listening",
        "emotional_validation",
        "gentle_questioning",
        "session_closing",
    }
    assert expected.issubset(prompt_names)


def test_in_memory_tools_roundtrip() -> None:
    """Verify in-memory session context and therapeutic memory tools."""
    sid = "test-session-1"
    saved = save_session_context(sid, language="en", tone="calm", notes="check-in")
    assert saved["status"] == "saved"
    assert get_session_context(sid)["tone"] == "calm"

    update_therapeutic_memory(sid, "focus", "stress management", consent_granted=True)
    assert get_therapeutic_memory(sid)["entries"]["focus"] == "stress management"
    assert get_session_status(sid)["memory_entries"] == 1

    deleted = delete_therapeutic_memory(sid, "focus")
    assert deleted["status"] == "deleted"
    assert get_session_status(sid)["memory_entries"] == 0
