# Web Backend API Guide

## 1. Setup

```powershell
cd C:\Users\zuni\Desktop\AI_Emotional_Support_MCP
uv sync
```

## 2. Environment Variables

Copy placeholders from `.env.example` into `.env` (never commit `.env` or real API keys):

- `APP_ENV=development`
- `DATABASE_URL=sqlite:///./data/ai_emotional_support.db`
- `FREE_TRIAL_MINUTES=30`
- `WEB_JWT_SECRET_KEY=` (required in `production`; ephemeral secret generated in `development` if unset)
- `WEB_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`
- `WEB_COOKIE_SECURE=false` (`true` in production HTTPS)
- `WEB_COOKIE_SAMESITE=lax` (`none` for cross-domain HTTPS frontends such as Vercel)

## 3. Database Migration Commands

```powershell
uv run alembic upgrade head
uv run alembic current
```

> For production PostgreSQL, set `DATABASE_URL` to a `postgresql+psycopg://...` (or `postgres://...`) DSN, run `alembic upgrade head`, and enable TLS + encryption at rest.

```powershell
# Offline PostgreSQL DDL verification
$env:DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/sukun"
uv run alembic upgrade head --sql
```

## 4. Starting the Backend

```powershell
uv run uvicorn ai_emotional_support_mcp.api.main:app --host 127.0.0.1 --port 8000 --reload
```

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`

## 5. Authentication Testing

- `POST /api/v1/auth/register` — `{ "email": "user@example.com", "password": "strong-password" }`
- `POST /api/v1/auth/login` — sets `HttpOnly`, `SameSite=Lax` cookie (`support_access_token`)
- `GET /api/v1/auth/me` — returns authenticated user ID and email
- `POST /api/v1/auth/logout` — revokes JWT and clears cookie

## 6. Session Testing

- `POST /api/v1/sessions` — creates a session owned by the authenticated user
- `GET /api/v1/sessions` — lists only the authenticated user's sessions
- `GET /api/v1/sessions/{session_id}` — returns session status and remaining 30-minute trial seconds
- `POST /api/v1/sessions/{session_id}/close` — closes the session

## 7. Conversation Testing

- `POST /api/v1/sessions/{session_id}/messages` — `{ "message": "Synthetic test message", "language": "en" }`
- `GET /api/v1/sessions/{session_id}/messages` — returns persisted messages for the owned session

## 8. Error Responses

- `401 Unauthorized` — missing, invalid, expired, or revoked token; generic login failure message
- `402 Payment Required` — 30-minute free trial expired
- `403 Forbidden` — attempting to access another user's session
- `409 Conflict` — duplicate email on registration
- `429 Too Many Requests` — rate limit exceeded
- `503 Service Unavailable` — database or AI providers temporarily unavailable

## 9. Security Notes

- Production deployment requires HTTPS (`WEB_COOKIE_SECURE=true`), a strong `WEB_JWT_SECRET_KEY`, and strict `WEB_CORS_ORIGINS`.
- Raw conversation text and API keys are never logged or returned in error responses.
