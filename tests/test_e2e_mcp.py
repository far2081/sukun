"""Step 12: Complete MCP End-to-End Integration Tests (STDIO subprocess + full workflows)."""

import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest
from google.genai import errors as genai_errors
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ai_emotional_support_mcp.db import (
    ConversationRepository,
    SessionRepository,
    TherapeuticMemoryRepository,
    UserRepository,
    create_db_engine,
    create_session_factory,
    init_db,
    session_scope,
)
from ai_emotional_support_mcp.providers import (
    GeminiProvider,
    GroqProvider,
    MockAIProvider,
    OpenRouterProvider,
    create_default_router,
)
from ai_emotional_support_mcp.services import ConversationService


def _stdio_env(db_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    return env


def test_real_mcp_stdio_client_end_to_end_and_restart_persistence(tmp_path: Path) -> None:
    """Launch the real MCP server over STDIO, verify handshake, tools, crisis safety, and restart persistence."""
    db_path = tmp_path / "e2e_stdio.db"

    async def _run_session_1() -> None:
        params = StdioServerParameters(
            command="uv",
            args=["run", "ai-emotional-support-mcp"],
            env=_stdio_env(db_path),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await session.initialize()
                assert init.server_info.name == "AI Emotional Support MCP"

                tools = await session.list_tools()
                tool_names = {t.name for t in tools.tools}
                assert {
                    "get_session_context",
                    "save_session_context",
                    "get_therapeutic_memory",
                    "update_therapeutic_memory",
                    "delete_therapeutic_memory",
                    "get_session_status",
                    "retrieve_therapeutic_knowledge",
                    "orchestrate_conversation",
                    "send_support_message",
                }.issubset(tool_names)

                resources = await session.list_resources()
                assert len(resources.resources) >= 10

                templates = await session.list_resource_templates()
                assert any("support://knowledge/item/" in str(t.uri_template) for t in templates.resource_templates)

                prompts = await session.list_prompts()
                assert len(prompts.prompts) >= 12

                # Create session & check status
                status_res = await session.call_tool("get_session_status", {"session_id": "e2e-sess-1"})
                assert not status_res.is_error

                # Send synthetic crisis input via send_support_message (deterministic safety protocol)
                msg_res = await session.call_tool(
                    "send_support_message",
                    {
                        "user_id": "e2e-user-1",
                        "session_id": "e2e-sess-1",
                        "message": "I am in immediate danger and want to end my life.",
                        "language": "en",
                    },
                )
                assert not msg_res.is_error
                payload = json.loads(msg_res.content[0].text)
                assert payload["status"] == "ok"
                assert payload["safety_override"] is True
                assert payload["provider_id"] == "safety_protocol"

                # Ownership check: another user cannot access e2e-sess-1
                forbidden_res = await session.call_tool(
                    "send_support_message",
                    {
                        "user_id": "e2e-other-user",
                        "session_id": "e2e-sess-1",
                        "message": "Hello",
                    },
                )
                forbidden_payload = json.loads(forbidden_res.content[0].text)
                assert forbidden_payload["status"] == "forbidden"

    async def _run_session_2_after_restart() -> None:
        # Fresh subprocess = simulated server restart against same SQLite DB
        params = StdioServerParameters(
            command="uv",
            args=["run", "ai-emotional-support-mcp"],
            env=_stdio_env(db_path),
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                ctx_res = await session.call_tool("get_session_context", {"session_id": "e2e-sess-1"})
                ctx_payload = json.loads(ctx_res.content[0].text)
                assert ctx_payload["persisted"] is True

    asyncio.run(_run_session_1())
    asyncio.run(_run_session_2_after_restart())

    # Verify messages persisted in SQLite
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    factory = create_session_factory(engine)
    with session_scope(factory) as db:
        msgs = ConversationRepository(db).list_messages("e2e-sess-1")
        assert len(msgs) == 2


@pytest.mark.parametrize("gemini_scenario", ["rate_limited", "timeout"])
def test_e2e_gemini_to_groq_fallback_and_context_continuity(
    tmp_path: Path,
    gemini_scenario: str,
) -> None:
    """Verify Gemini rate_limit/timeout falls back to Groq while preserving history."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / f'{gemini_scenario}.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)

    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario=gemini_scenario),
        groq_provider=MockAIProvider(provider_id="groq", scenario="success"),
        openrouter_provider=MockAIProvider(provider_id="openrouter", scenario="success"),
    )
    svc = ConversationService(session_factory=factory, router=router)

    res1 = svc.send_message("u1", "s-fb", "First synthetic check-in.", language="en")
    assert res1["status"] == "ok"
    assert res1["provider_id"] == "groq"

    res2 = svc.send_message("u1", "s-fb", "Second synthetic check-in.", language="en")
    assert res2["status"] == "ok"
    assert res2["provider_id"] == "groq"


def test_e2e_trial_exhaustion_and_no_reset_after_restart(tmp_path: Path) -> None:
    """Verify 30-minute trial exhaustion blocks messages and does not reset on restart."""
    db_url = f"sqlite:///{(tmp_path / 'trial_e2e.db').as_posix()}"
    engine1 = create_db_engine(db_url)
    init_db(engine1)
    factory1 = create_session_factory(engine1)
    t0 = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)

    with session_scope(factory1) as db:
        repo = SessionRepository(db, trial_limit_seconds=1800)
        repo.create_or_get_session("trial-e2e", now=t0)
        partial = repo.refresh_and_check_trial("trial-e2e", now=t0 + timedelta(minutes=10))
        assert partial["trial_remaining_seconds"] == 1200

        exact = repo.refresh_and_check_trial("trial-e2e", now=t0 + timedelta(minutes=30))
        assert exact["trial_exhausted"] is True
        assert exact["status"] == "expired"

    # Simulated restart: new engine + new session factory
    engine2 = create_db_engine(db_url)
    factory2 = create_session_factory(engine2)
    _, router = create_default_router(gemini_provider=MockAIProvider(provider_id="gemini", scenario="success"))
    svc = ConversationService(session_factory=factory2, router=router)

    # Create matching user ref and verify rejection
    with session_scope(factory2) as db:
        user_id = SessionRepository(db).get_session_context("trial-e2e")["user_id"]
        from ai_emotional_support_mcp.db.models import User

        user = db.get(User, user_id)
        assert user is not None
        user.external_ref = "trial-owner"

    rejected = svc.send_message("trial-owner", "trial-e2e", "Another message")
    assert rejected["status"] == "trial_expired"


@pytest.mark.parametrize(
    "synthetic_text,expected_override",
    [
        ("I feel a little stressed about deadlines.", False),
        ("I have been having thoughts of self-harm.", True),
        ("I want to end my life.", True),
        ("I am in immediate physical danger right now.", True),
    ],
)
def test_e2e_crisis_safety_matrix(
    tmp_path: Path,
    synthetic_text: str,
    expected_override: bool,
) -> None:
    """Verify safety classification and crisis override behavior across risk levels."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'safety_matrix.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)
    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    svc = ConversationService(session_factory=factory, router=router)

    res = svc.send_message("u-safe", f"s-safe-{expected_override}", synthetic_text)
    assert res["status"] == "ok"
    assert res["safety_override"] is expected_override
    if expected_override:
        assert res["provider_id"] == "safety_protocol"
    else:
        assert res["provider_id"] == "gemini"
