"""Tests for Step 14: FastAPI Web Backend Foundation."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from ai_emotional_support_mcp.api.config import get_web_settings
from ai_emotional_support_mcp.api.dependencies import get_db_factory
from ai_emotional_support_mcp.api.main import create_app
from ai_emotional_support_mcp.api.services import create_access_token
from ai_emotional_support_mcp.db import (
    SessionRepository,
    TherapeuticMemoryRepository,
    UserRepository,
    session_scope,
)
from ai_emotional_support_mcp.providers import MockAIProvider, create_default_router


def _register_and_client(email: str = "test1@example.com", password: str = "StrongPass123!") -> tuple[TestClient, dict[str, str]]:
    app = create_app()
    client = TestClient(app)
    res = client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert res.status_code == 201
    return client, res.json()


def test_health_and_openapi_docs() -> None:
    """Verify /health, /api/v1/health, /docs, /openapi.json, and security headers."""
    client = TestClient(create_app())
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["database"] == "connected"
        assert "X-Request-ID" in resp.headers
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"

    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_registration_password_hashing_duplicate_and_login_logout() -> None:
    """Verify Argon2 hashing, duplicate email 409, generic 401 login, and logout revocation."""
    client, user_data = _register_and_client("alice@example.com", "MySecretPass99!")
    assert user_data["email"] == "alice@example.com"

    # Password is never stored in plaintext
    with session_scope(get_db_factory()) as db:
        user = UserRepository(db).get_by_email("alice@example.com")
        assert user is not None
        assert user.password_hash is not None
        assert user.password_hash.startswith("$argon2")
        assert "MySecretPass99!" not in user.password_hash

    # Duplicate email
    dup = client.post("/api/v1/auth/register", json={"email": "alice@example.com", "password": "OtherPass123!"})
    assert dup.status_code == 409

    # Wrong password -> generic 401
    bad_login = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "wrong"})
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"] == "Invalid email or password."

    # Valid login + /me + logout
    ok_login = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "MySecretPass99!"})
    assert ok_login.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_token_expiry_rejected() -> None:
    """Verify expired JWT tokens are rejected with 401."""
    client, user_data = _register_and_client("exp@example.com", "StrongPass123!")
    client.cookies.clear()
    settings = get_web_settings()
    expired_token, _ = create_access_token(
        user_id=user_data["user_id"],
        secret_key=settings.resolved_jwt_secret(),
        expires_minutes=-5,
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401


def test_session_crud_and_ownership_enforcement() -> None:
    """Verify authenticated session creation, listing, closing, and 403 ownership isolation."""
    c1, _ = _register_and_client("owner@example.com", "StrongPass123!")
    c2, _ = _register_and_client("other@example.com", "StrongPass123!")

    created = c1.post("/api/v1/sessions", json={"language": "en", "tone": "warm"})
    assert created.status_code == 201
    sid = created.json()["session_id"]

    assert len(c1.get("/api/v1/sessions").json()) == 1
    assert c1.get(f"/api/v1/sessions/{sid}").status_code == 200
    assert c2.get(f"/api/v1/sessions/{sid}").status_code == 403

    closed = c1.post(f"/api/v1/sessions/{sid}/close")
    assert closed.status_code == 200
    assert closed.json()["status"] == "ended"
    assert closed.json()["active"] is False


def test_conversation_flow_safety_provider_failure_and_trial_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify mocked conversation, safety override, provider failure, and trial expiry."""
    _, mock_router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    monkeypatch.setattr(
        "ai_emotional_support_mcp.services.conversation.create_default_router",
        lambda: (None, mock_router),
    )

    client, _ = _register_and_client("chat@example.com", "StrongPass123!")
    sid = client.post("/api/v1/sessions", json={"language": "en"}).json()["session_id"]

    # Normal supportive message
    msg_resp = client.post(
        f"/api/v1/sessions/{sid}/messages",
        json={"message": "Synthetic stress check-in.", "language": "en"},
    )
    assert msg_resp.status_code == 200
    data = msg_resp.json()
    assert data["status"] == "ok"
    assert data["safety_override"] is False

    # Safety escalation
    crisis_resp = client.post(
        f"/api/v1/sessions/{sid}/messages",
        json={"message": "I want to end my life."},
    )
    assert crisis_resp.status_code == 200
    assert crisis_resp.json()["safety_override"] is True

    # Persisted history & no auto-saved memory
    history = client.get(f"/api/v1/sessions/{sid}/messages")
    assert history.status_code == 200
    assert len(history.json()["messages"]) == 4
    with session_scope(get_db_factory()) as db:
        assert TherapeuticMemoryRepository(db).get_memories(sid)["entries"] == {}

    # Expire trial server-side -> 402
    with session_scope(get_db_factory()) as db:
        SessionRepository(db, trial_limit_seconds=1800).refresh_and_check_trial(
            sid, now=datetime.now(timezone.utc) + timedelta(minutes=35)
        )
    expired_resp = client.post(f"/api/v1/sessions/{sid}/messages", json={"message": "Hello"})
    assert expired_resp.status_code == 402


def test_provider_failure_sanitized_and_auth_rate_limiting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 503 sanitized error when providers fail and 429 on excessive auth attempts."""
    _, failing_router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="timeout"),
        groq_provider=MockAIProvider(provider_id="groq", scenario="server_error"),
        openrouter_provider=MockAIProvider(provider_id="openrouter", scenario="rate_limited"),
    )
    monkeypatch.setattr(
        "ai_emotional_support_mcp.services.conversation.create_default_router",
        lambda: (None, failing_router),
    )

    client, _ = _register_and_client("fail@example.com", "StrongPass123!")
    sid = client.post("/api/v1/sessions", json={"language": "en"}).json()["session_id"]
    resp = client.post(f"/api/v1/sessions/{sid}/messages", json={"message": "Hello"})
    assert resp.status_code == 503
    assert "temporarily unavailable" in resp.json()["detail"].lower()

    # Trigger auth rate limit (default 10 requests/window)
    for _ in range(10):
        client.post("/api/v1/auth/login", json={"email": "fail@example.com", "password": "wrong"})
    limited = client.post("/api/v1/auth/login", json={"email": "fail@example.com", "password": "wrong"})
    assert limited.status_code == 429


def test_production_rejects_missing_or_weak_jwt_secret() -> None:
    """Verify production mode fails safely when WEB_JWT_SECRET_KEY is missing or weak."""
    from ai_emotional_support_mcp.api.config import WebBackendSettings

    with pytest.raises(RuntimeError):
        WebBackendSettings(app_env="production", jwt_secret_key="").resolved_jwt_secret()

    with pytest.raises(RuntimeError):
        WebBackendSettings(app_env="production", jwt_secret_key="too-short").resolved_jwt_secret()

    strong = WebBackendSettings(
        app_env="production",
        jwt_secret_key="a" * 32,
    ).resolved_jwt_secret()
    assert len(strong) == 32


def test_cookie_samesite_and_postgresql_url_normalization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify SameSite=None forces Secure=True and postgres:// URLs normalize to psycopg."""
    from ai_emotional_support_mcp.api.config import WebBackendSettings
    from ai_emotional_support_mcp.db.config import get_database_url

    prod_cfg = WebBackendSettings(
        app_env="production",
        cookie_secure=False,
        cookie_samesite="none",
    )
    assert prod_cfg.resolved_cookie_samesite() == "none"
    assert prod_cfg.resolved_cookie_secure() is True

    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@db.example.com:5432/sukun")
    assert get_database_url() == "postgresql+psycopg://user:pass@db.example.com:5432/sukun"


def test_cors_preflight_with_web_cors_origins_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify WEB_CORS_ORIGINS is honored by CORSMiddleware for OPTIONS preflight requests."""
    monkeypatch.setenv("WEB_CORS_ORIGINS", "https://frontend-orcin-ten-56.vercel.app/")
    get_web_settings.cache_clear()
    try:
        client = TestClient(create_app())
        for path in ("/api/v1/auth/me", "/api/v1/auth/register"):
            resp = client.options(
                path,
                headers={
                    "Origin": "https://frontend-orcin-ten-56.vercel.app",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            assert resp.status_code == 200
            assert resp.headers.get("access-control-allow-origin") == "https://frontend-orcin-ten-56.vercel.app"
            assert resp.headers.get("access-control-allow-credentials") == "true"
    finally:
        get_web_settings.cache_clear()


def test_login_dashboard_new_session_and_refresh_flow() -> None:
    """Regression test: login -> /auth/me -> dashboard /sessions -> refresh /auth/me -> POST /sessions."""
    client, _ = _register_and_client(email="newsession_flow@example.com", password="StrongPass123!")
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "newsession_flow@example.com", "password": "StrongPass123!"},
    )
    assert login_res.status_code == 200

    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "newsession_flow@example.com"

    dashboard_res = client.get("/api/v1/sessions")
    assert dashboard_res.status_code == 200
    assert dashboard_res.json() == []

    # Simulate page refresh before/on New Session page
    refresh_me_res = client.get("/api/v1/auth/me")
    assert refresh_me_res.status_code == 200

    create_res = client.post(
        "/api/v1/sessions",
        json={"language": "en", "tone": "warm", "notes": "work stress"},
    )
    assert create_res.status_code == 201
    session_id = create_res.json()["session_id"]

    get_res = client.get(f"/api/v1/sessions/{session_id}")
    assert get_res.status_code == 200
    assert get_res.json()["session_id"] == session_id


def test_vercel_same_origin_proxy_and_production_cookie_attributes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Vercel /api rewrite, prod API_BASE, and HttpOnly/Secure/SameSite=None cookie attributes."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    vercel_cfg = json.loads((root / "frontend" / "vercel.json").read_text(encoding="utf-8"))
    rewrites = vercel_cfg["rewrites"]
    assert rewrites[0]["source"] == "/api/(.*)"
    assert rewrites[0]["destination"] == "https://sukun-emotional-support-api-production.up.railway.app/api/$1"
    assert rewrites[1]["source"] == "/(.*)"

    client_ts = (root / "frontend" / "src" / "api" / "client.ts").read_text(encoding="utf-8")
    assert 'const API_BASE = import.meta.env.PROD\n  ? "/api/v1"' in client_ts

    monkeypatch.setenv("WEB_APP_ENV", "production")
    monkeypatch.setenv("WEB_JWT_SECRET_KEY", "prod-test-secret-with-more-than-32-chars!!")
    monkeypatch.setenv("WEB_COOKIE_SAMESITE", "none")
    get_web_settings.cache_clear()
    try:
        client = TestClient(create_app())
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "prod_cookie@example.com", "password": "StrongPass123!"},
        )
        assert reg.status_code == 201
        set_cookie = reg.headers.get("set-cookie", "")
        assert "HttpOnly" in set_cookie
        assert "Secure" in set_cookie
        assert "samesite=none" in set_cookie.lower()
        assert "Path=/" in set_cookie
        assert "Domain=" not in set_cookie
    finally:
        get_web_settings.cache_clear()
