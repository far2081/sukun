"""Database configuration loaded from environment variables."""

import os
from pathlib import Path

DEFAULT_DATABASE_URL = "sqlite:///./data/ai_emotional_support.db"
DEFAULT_FREE_TRIAL_MINUTES = 30


def get_database_url() -> str:
    """Return the configured SQLAlchemy database URL."""
    url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL).strip() or DEFAULT_DATABASE_URL
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgres://")
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
        raw_path = url.removeprefix("sqlite:///")
        db_path = Path(raw_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
    return url


def get_free_trial_seconds() -> int:
    """Return the server-enforced free trial duration in seconds (default 1800s / 30 min)."""
    minutes = int(os.getenv("FREE_TRIAL_MINUTES", str(DEFAULT_FREE_TRIAL_MINUTES)))
    return max(60, minutes * 60)
