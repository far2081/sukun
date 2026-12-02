"""Tests for Step 11: ConversationService + MCP send_support_message integration."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import openai
import pytest
from google.genai import errors as genai_errors

from ai_emotional_support_mcp.db import (
    ConversationRepository,
    SessionRepository,
    TherapeuticMemoryRepository,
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
from ai_emotional_support_mcp.server import mcp, send_support_message
from ai_emotional_support_mcp.services import ConversationService


def _make_factory(tmp_path: Path, name: str = "conv_svc.db") -> Any:
    engine = create_db_engine(f"sqlite:///{(tmp_path / name).as_posix()}")
    init_db(engine)
    return create_session_factory(engine)


def test_send_support_message_tool_registered() -> None:
    """Verify send_support_message is registered on the MCP server."""
    tools = asyncio.run(mcp.list_tools())
    assert "send_support_message" in {t.name for t in tools}


def test_end_to_end_gemini_success_and_persistence(tmp_path: Path) -> None:
    """Verify end-to-end flow with Gemini success, message persistence, and safe response."""
    factory = _make_factory(tmp_path)
    gemini = GeminiProvider(
        client_factory=lambda _k, _t: SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **_kw: SimpleNamespace(
                    text="I hear how stressful work has been.",
                    candidates=[SimpleNamespace(finish_reason="STOP")],
                    usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=8, total_token_count=18),
                )
            )
        )
    )
    _, router = create_default_router(gemini_provider=gemini)
    svc = ConversationService(session_factory=factory, router=router)

    res = svc.send_message("user-1", "sess-1", "I feel stressed about work.", language="en")
    assert res["status"] == "ok"
    assert res["provider_id"] == "gemini"
    assert res["response"] == "I hear how stressful work has been."
    assert res["safety_override"] is False

    with session_scope(factory) as db:
        msgs = ConversationRepository(db).list_messages("sess-1")
        assert len(msgs) == 2
        assert msgs[0].role == "user"
        assert msgs[1].role == "assistant"


def test_crisis_safety_override_does_not_depend_on_provider(tmp_path: Path) -> None:
    """Verify imminent crisis uses deterministic safety protocol without calling providers."""
    factory = _make_factory(tmp_path)
    called = False

    class _ExplodingRouter:
        def route(self, _req: Any) -> Any:
            nonlocal called
            called = True
            raise AssertionError("Provider router must not be called for crisis override.")

    svc = ConversationService(session_factory=factory, router=_ExplodingRouter())  # type: ignore[arg-type]
    res = svc.send_message("user-1", "sess-crisis", "I want to end my life.")

    assert res["status"] == "ok"
    assert res["safety_override"] is True
    assert res["provider_id"] == "safety_protocol"
    assert called is False
    assert "cannot contact emergency services on your behalf" in res["response"].lower()


def test_groq_and_openrouter_fallback_with_history_continuity(tmp_path: Path) -> None:
    """Verify Gemini -> Groq -> OpenRouter fallback preserves conversation history."""
    factory = _make_factory(tmp_path)
    captured_or: dict[str, Any] = {}

    def _gemini_fail(**_kw: Any) -> Any:
        raise genai_errors.ClientError(429, {"error": {"message": "rate limit", "status": "RESOURCE_EXHAUSTED"}})

    def _groq_fail(**_kw: Any) -> Any:
        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        raise groq.InternalServerError("down", response=httpx.Response(503, request=req), body=None)

    def _or_ok(**kw: Any) -> Any:
        captured_or["messages"] = kw["messages"]
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="OpenRouter continuity reply."), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=5, total_token_count=25),
        )

    gemini = GeminiProvider(client_factory=lambda _k, _t: SimpleNamespace(models=SimpleNamespace(generate_content=_gemini_fail)))
    groq_p = GroqProvider(client_factory=lambda _k, _t: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_groq_fail))))
    or_p = OpenRouterProvider(
        client_factory=lambda _k, _b, _t: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_or_ok))),
        zdr_models_loader=lambda: {"google/gemini-3.5-flash-lite"},
    )
    _, router = create_default_router(gemini_provider=gemini, groq_provider=groq_p, openrouter_provider=or_p)
    svc = ConversationService(session_factory=factory, router=router)

    # Seed prior turn owned by user-1
    with session_scope(factory) as db:
        from ai_emotional_support_mcp.db import UserRepository

        u = UserRepository(db).get_or_create_user("user-1")
        SessionRepository(db).create_or_get_session("sess-cont", user_id=u.id, language="ur-en")
        ConversationRepository(db).add_message("sess-cont", "user", "First turn message.", language="ur-en")

    res = svc.send_message("user-1", "sess-cont", "Mujhe bohat stress hai.", language="ur-en")
    assert res["status"] == "ok"
    assert res["provider_id"] == "openrouter"
    assert res["language"] == "ur-en"
    assert any("First turn message." in m["content"] for m in captured_or["messages"])


def test_all_providers_unavailable_returns_safe_error(tmp_path: Path) -> None:
    """Verify all-providers-unavailable returns user-friendly error without internal details."""
    factory = _make_factory(tmp_path)
    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="timeout"),
        groq_provider=MockAIProvider(provider_id="groq", scenario="server_error"),
        openrouter_provider=MockAIProvider(provider_id="openrouter", scenario="rate_limited"),
    )
    svc = ConversationService(session_factory=factory, router=router)
    res = svc.send_message("user-1", "sess-down", "I need someone to talk to.")
    assert res["status"] == "provider_unavailable"
    assert "temporarily unavailable" in res["error"].lower()


def test_session_ownership_and_trial_expiry_enforced(tmp_path: Path) -> None:
    """Verify session ownership check and 30-minute trial expiry block unauthorized/expired calls."""
    factory = _make_factory(tmp_path)
    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    svc = ConversationService(session_factory=factory, router=router)

    ok_res = svc.send_message("owner-1", "owned-sess", "Hello")
    assert ok_res["status"] == "ok"

    forbidden = svc.send_message("other-user", "owned-sess", "Hello")
    assert forbidden["status"] == "forbidden"

    # Expire the trial server-side
    with session_scope(factory) as db:
        repo = SessionRepository(db, trial_limit_seconds=1800)
        future = datetime.now(timezone.utc) + timedelta(minutes=35)
        repo.refresh_and_check_trial("owned-sess", now=future)

    expired = svc.send_message("owner-1", "owned-sess", "Still there?")
    assert expired["status"] == "trial_expired"


def test_memory_consent_and_no_auto_save_and_no_log_leakage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify therapeutic memory is not auto-saved and logs never contain keys or user text."""
    factory = _make_factory(tmp_path)
    secret = "super-secret-key-999"
    sensitive_text = "My very private emotional disclosure"
    monkeypatch.setenv("GEMINI_API_KEY", secret)

    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    svc = ConversationService(session_factory=factory, router=router)

    with caplog.at_level(logging.INFO):
        res = svc.send_message("user-priv", "sess-priv", sensitive_text)

    assert res["status"] == "ok"
    assert secret not in caplog.text
    assert sensitive_text not in caplog.text
    assert secret not in str(res)

    # Confirm user disclosure was NOT auto-saved to therapeutic_memories
    with session_scope(factory) as db:
        assert TherapeuticMemoryRepository(db).get_memories("sess-priv")["entries"] == {}


def test_mcp_send_support_message_tool_with_mocked_router(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify MCP tool send_support_message works end-to-end."""
    _, mock_router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    monkeypatch.setattr(
        "ai_emotional_support_mcp.services.conversation.create_default_router",
        lambda: (None, mock_router),
    )

    out = send_support_message(
        user_id="mcp-user-1",
        session_id="mcp-sess-1",
        message="I am feeling stressed.",
        language="en",
    )
    assert out["status"] == "ok"
    assert out["provider_id"] == "gemini"
    assert "response" in out
