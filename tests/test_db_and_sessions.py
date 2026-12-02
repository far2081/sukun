"""Tests for Step 10: Persistent Database, Therapeutic Memory & Session Management."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import inspect

import ai_emotional_support_mcp.server as server_module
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
from ai_emotional_support_mcp.server import (
    get_session_context,
    get_session_status,
    get_therapeutic_memory,
    save_session_context,
    update_therapeutic_memory,
)


def test_database_initialization_creates_all_tables(tmp_path: Path) -> None:
    """Verify SQLAlchemy 2.x schema creates all 7 expected tables."""
    db_url = f"sqlite:///{(tmp_path / 'init.db').as_posix()}"
    engine = create_db_engine(db_url)
    init_db(engine)

    tables = set(inspect(engine).get_table_names())
    assert {
        "users",
        "user_consent_preferences",
        "support_sessions",
        "conversations",
        "conversation_messages",
        "therapeutic_memories",
        "session_usage_records",
    }.issubset(tables)


def test_session_persists_across_server_restart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify saved session context and memory survive a simulated server restart."""
    db_url = f"sqlite:///{(tmp_path / 'restart.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    server_module._DB_FACTORY = None
    server_module._DB_URL = None

    save_session_context("restart-sess", language="ur-en", tone="gentle", notes="first turn")
    update_therapeutic_memory("restart-sess", "goal", "sleep better", consent_granted=True)

    # Simulate server restart by clearing cached factory/URL
    server_module._DB_FACTORY = None
    server_module._DB_URL = None

    ctx = get_session_context("restart-sess")
    mem = get_therapeutic_memory("restart-sess")
    status = get_session_status("restart-sess")

    assert ctx["persisted"] is True
    assert ctx["language"] == "ur-en"
    assert ctx["notes"] == "first turn"
    assert mem["entries"]["goal"] == "sleep better"
    assert status["memory_entries"] == 1
    assert status["is_placeholder"] is False


def test_conversation_persistence_and_repository_crud(tmp_path: Path) -> None:
    """Verify conversation and message persistence with language and safety classification."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'conv.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)

    with session_scope(factory) as db:
        conv_repo = ConversationRepository(db)
        conv_repo.add_message(
            session_id="conv-1",
            role="user",
            content="I feel very stressed today.",
            language="en",
            safety_category="EMOTIONAL_DISTRESS",
        )
        conv_repo.add_message(
            session_id="conv-1",
            role="assistant",
            content="I hear how heavy today feels.",
            language="en",
            safety_category="NO_SAFETY_CONCERN",
        )

    with session_scope(factory) as db:
        msgs = ConversationRepository(db).list_messages("conv-1")
        assert len(msgs) == 2
        assert msgs[0].role == "user"
        assert msgs[0].safety_category == "EMOTIONAL_DISTRESS"
        assert msgs[1].role == "assistant"


def test_therapeutic_memory_consent_secret_rejection_and_user_deletion(tmp_path: Path) -> None:
    """Verify consent gating, secret key rejection, and full user data deletion."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'consent.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)

    with session_scope(factory) as db:
        mem_repo = TherapeuticMemoryRepository(db)
        # Without consent, storing memory is refused
        denied = mem_repo.update_memory("s-consent", "topic", "work stress")
        assert denied["status"] == "consent_required"

        # Sensitive keys like api_key or password are always rejected
        rejected = mem_repo.update_memory("s-consent", "api_key", "secret", consent_granted=True)
        assert rejected["status"] == "rejected_sensitive_key"

        # With consent, non-sensitive memory is stored
        allowed = mem_repo.update_memory("s-consent", "topic", "work stress", consent_granted=True)
        assert allowed["status"] == "updated"

        ctx = SessionRepository(db).get_session_context("s-consent")
        user_id = ctx["user_id"]

    # Delete all user data (cascades session, consent, memory)
    with session_scope(factory) as db:
        deleted = UserRepository(db).delete_user_data(user_id)
        assert deleted is True

    with session_scope(factory) as db:
        assert TherapeuticMemoryRepository(db).get_memories("s-consent")["entries"] == {}


def test_session_timer_and_30_minute_trial_enforcement(tmp_path: Path) -> None:
    """Verify server-side duration tracking and 30-minute (1800s) free trial expiry."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'trial.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)
    t0 = datetime(2026, 12, 2, 12, 0, 0, tzinfo=timezone.utc)

    with session_scope(factory) as db:
        repo = SessionRepository(db, trial_limit_seconds=1800)
        repo.create_or_get_session("trial-1", now=t0)
        mid = repo.refresh_and_check_trial("trial-1", now=t0 + timedelta(minutes=15))
        assert mid["active"] is True
        assert mid["duration_seconds"] == 900
        assert mid["trial_remaining_seconds"] == 900
        assert mid["trial_exhausted"] is False

        expired = repo.refresh_and_check_trial("trial-1", now=t0 + timedelta(minutes=35))
        assert expired["active"] is False
        assert expired["status"] == "expired"
        assert expired["duration_seconds"] == 1800
        assert expired["trial_remaining_seconds"] == 0
        assert expired["trial_exhausted"] is True


def test_database_transaction_rollback_on_error(tmp_path: Path) -> None:
    """Verify failed transactions roll back cleanly without partial writes."""
    engine = create_db_engine(f"sqlite:///{(tmp_path / 'rollback.db').as_posix()}")
    init_db(engine)
    factory = create_session_factory(engine)

    with pytest.raises(RuntimeError):
        with session_scope(factory) as db:
            SessionRepository(db).save_session_context("rollback-s1", notes="should not persist")
            raise RuntimeError("Simulated failure")

    with session_scope(factory) as db:
        ctx = SessionRepository(db).get_session_context("rollback-s1")
        assert ctx["persisted"] is False
