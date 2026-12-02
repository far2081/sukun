# Web Backend Architecture (`AI_Emotional_Support_MCP`)

## High-Level Request Flow

```text
Browser (Future Frontend)
  ↓ HTTPS
FastAPI Web Backend (CORS, Security Headers, Request ID, Rate Limiting)
  ↓
Authentication & Session Manager (Argon2id + HttpOnly JWT Cookie / Bearer)
  ↓
Conversation & Session API (/api/v1/sessions/*)
  ↓
Existing ConversationService
  ↓
Safety-First ConversationOrchestrator (Safety → Intent → Emotion → Strategy → Knowledge)
  ↓
AIProviderRouter (Gemini [10] → Groq [20] → OpenRouter ZDR [30])
```

## Design Boundaries

- **MCP Server Isolation:** The existing STDIO MCP server (`src/ai_emotional_support_mcp/server.py`) remains a separate internal integration layer and is never exposed directly to unauthenticated public browser clients.
- **Shared Core Services:** FastAPI routes delegate all conversation orchestration, safety escalation, and AI provider routing to `ConversationService`, avoiding any duplication of therapeutic or failover logic.
- **Server-Side Trial Enforcement:** The 30-minute free trial (`SessionRepository.refresh_and_check_trial`) is tracked and enforced strictly on the server in UTC.
- **Database Migration Path:** SQLite + Alembic (`0001_initial_schema`, `0002_add_user_auth_fields`) are used for local development; PostgreSQL with TLS and encrypted storage is recommended before multi-instance production deployment.
