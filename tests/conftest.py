"""Shared pytest fixtures ensuring isolated temporary SQLite databases."""

from pathlib import Path

import pytest

import ai_emotional_support_mcp.server as server_module
from ai_emotional_support_mcp.api.dependencies import reset_backend_state


@pytest.fixture(autouse=True)
def isolated_sqlite_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point DATABASE_URL to a temporary SQLite file for every test."""
    db_file = tmp_path / "test_support.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    server_module._DB_FACTORY = None
    server_module._DB_URL = None
    reset_backend_state()
