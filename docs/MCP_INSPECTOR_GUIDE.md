# MCP Inspector Guide (Local Development & Testing)

This guide explains how to launch and use the official **MCP Inspector** locally to inspect and test `AI_Emotional_Support_MCP` over STDIO transport.

> **Important:** MCP Inspector is a local development and debugging tool, not the customer-facing web frontend. Never expose the Inspector or local STDIO server publicly.

---

## 1. Prerequisites

- **Python:** 3.11+ (project uses 3.12 via `uv`)
- **uv:** installed and available in `PATH` (`C:\Users\zuni\.local\bin`)
- **Node.js & npm:** required by `@modelcontextprotocol/inspector` (verified with Node.js v24+ and npm 11+)
- **Project dependencies synced:** `uv sync`

---

## 2. Exact Windows PowerShell Commands

Open PowerShell in the project root:

```powershell
cd C:\Users\zuni\Desktop\AI_Emotional_Support_MCP
```

If `uv` is not on your `PATH` in a new shell:

```powershell
$env:Path = "C:\Users\zuni\.local\bin;$env:Path"
```

### Option A — Launch via Official MCP Inspector (`npx`)

```powershell
npx --yes @modelcontextprotocol/inspector uv --directory C:\Users\zuni\Desktop\AI_Emotional_Support_MCP run ai-emotional-support-mcp
```

### Option B — Launch via MCP Python SDK CLI (`mcp dev`)

```powershell
uv run mcp dev src/ai_emotional_support_mcp/server.py
```

### Option C — Connect over Authenticated Streamable HTTP (`/mcp`)

1. Start the HTTP MCP server in PowerShell:
   ```powershell
   uv run ai-emotional-support-mcp-http
   ```
   *(Or `uv run uvicorn ai_emotional_support_mcp.api.main:app --host 127.0.0.1 --port 8000`)*
2. Obtain an authenticated Bearer token (via `POST /api/v1/auth/login` or `create_access_token` in local dev). Never paste real production secrets into logs or documentation.
3. Launch MCP Inspector and select **Streamable HTTP**:
   - **URL:** `http://127.0.0.1:8000/mcp`
   - **Header:** `Authorization: Bearer <your-local-jwt-token>`
   Or inspect via CLI:
   ```powershell
   npx --yes @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --header "Authorization: Bearer <your-local-jwt-token>" --method tools/list
   ```

---

## 3. Exact Inspector Startup Configuration

When configuring STDIO transport in the MCP Inspector UI:

- **Transport Type:** `STDIO`
- **Command:** `uv`
- **Arguments:** `--directory C:\Users\zuni\Desktop\AI_Emotional_Support_MCP run ai-emotional-support-mcp`
- **Optional isolated test DB (recommended for testing):** set `DATABASE_URL=sqlite:///./data/inspector_test.db` in the Inspector environment variables panel so you do not touch other local data.

---

## 4. Connecting to the Local STDIO MCP Server

1. Run Option A or Option B in PowerShell.
2. Open the local Inspector URL printed in the terminal (typically `http://localhost:6274` with the session auth token shown in the console).
3. Click **Connect** in the left sidebar.
4. Confirm the server initializes as **`AI Emotional Support MCP`**.

---

## 5. Inspecting and Testing Tools

Open the **Tools** tab in MCP Inspector to view schemas and run safe synthetic tests on all 9 tools:

1. `get_session_context` — retrieve persistent session context (`session_id`)
2. `save_session_context` — create/update session context (`session_id`, `language`, `tone`, `notes`)
3. `get_therapeutic_memory` — read consent-gated memory (`session_id`)
4. `update_therapeutic_memory` — write minimal memory (`session_id`, `key`, `value`, `consent_granted`)
5. `delete_therapeutic_memory` — delete a key or clear session memory (`session_id`, `key`)
6. `get_session_status` — check server-side 30-minute trial timer & status (`session_id`)
7. `retrieve_therapeutic_knowledge` — query curated non-clinical knowledge (`topic`, `approach`, `situation`, `language`, `limit`)
8. `orchestrate_conversation` — inspect safety-first orchestration output (`user_message`, `language`, `session_context`, `journey_phase`)
9. `send_support_message` — end-to-end message pipeline (`user_id`, `session_id`, `message`, `language`)

> Use synthetic test inputs only (e.g., `"Synthetic stress check-in"`). Do not enter real personal disclosures.

---

## 6. Inspecting Resources and Prompts

- **Resources tab:** Inspect all 10 static resources (`support://principles/*`, `support://approaches/supported`, `support://policy/*`, `support://safety/escalation`, `support://knowledge/*`) and the dynamic template `support://knowledge/item/{resource_id}` (e.g., `support://knowledge/item/grounding`).
- **Prompts tab:** Inspect all 12 modular prompts (`therapeutic_conversation`, `reflective_listening`, `emotional_validation`, `gentle_questioning`, `session_closing`, `knowledge_informed_support`, `safety_aware_support`, `grounding_support`, `grief_support`, `relationship_support`, `stress_support`, `conversation_orchestration`) and preview rendered messages with sample arguments.

---

## 7. Stopping Inspector and the Server

Return to the PowerShell terminal where you launched Inspector and press **`Ctrl + C`**. This stops both the Inspector web UI/proxy and the STDIO MCP server subprocess.

---

## 8. Troubleshooting

- **`uv` not recognized:** Add `C:\Users\zuni\.local\bin` to `PATH` or restart PowerShell.
- **First `npx` launch is slow:** `npx` downloads `@modelcontextprotocol/inspector` on the first run; subsequent launches are fast.
- **Port already in use:** Stop any previous Inspector process or press `Ctrl + C` in the existing terminal.
- **Session ownership error (`forbidden`):** Use the same `user_id` that originally created the `session_id` in `send_support_message`.

---

## 9. Security Precautions

- Keep Inspector bound to `localhost` only; never expose it on a public network.
- Never paste or commit real API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`) into documentation or Inspector screenshots.
- Use isolated test `session_id` values and synthetic messages during inspection.
