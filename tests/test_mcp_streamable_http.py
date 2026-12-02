"""Step 14.2: Real MCP Streamable HTTP transport integration tests."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from ai_emotional_support_mcp.api.services import create_access_token


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_streamable_http_mcp_client_auth_and_multi_session(tmp_path: Path) -> None:
    """Verify real Streamable HTTP MCP client handshake, auth, ownership, and clean shutdown."""
    port = _free_port()
    db_path = tmp_path / "mcp_http.db"
    jwt_secret = "test-streamable-http-secret-32chars!!"
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    env["WEB_JWT_SECRET_KEY"] = jwt_secret

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "ai_emotional_support_mcp.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        base_url = f"http://127.0.0.1:{port}"
        for _ in range(40):
            try:
                if httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)

        # 1. Unauthenticated /mcp must be denied with 401
        unauth = httpx.post(f"{base_url}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert unauth.status_code == 401

        # 2. Register two independent users
        r1 = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={"email": "mcp_a@example.com", "password": "Password123!"},
        )
        r2 = httpx.post(
            f"{base_url}/api/v1/auth/register",
            json={"email": "mcp_b@example.com", "password": "Password123!"},
        )
        assert r1.status_code == 201 and r2.status_code == 201
        user_a_id = r1.json()["user_id"]
        user_b_id = r2.json()["user_id"]

        token_a, _ = create_access_token(user_id=user_a_id, secret_key=jwt_secret)
        token_b, _ = create_access_token(user_id=user_b_id, secret_key=jwt_secret)

        async def _verify_clients() -> None:
            mcp_url = f"{base_url}/mcp"
            async with (
                httpx2.AsyncClient(headers={"Authorization": f"Bearer {token_a}"}) as http_a,
                httpx2.AsyncClient(headers={"Authorization": f"Bearer {token_b}"}) as http_b,
            ):
                async with (
                    streamable_http_client(mcp_url, http_client=http_a) as (ra, wa),
                    streamable_http_client(mcp_url, http_client=http_b) as (rb, wb),
                ):
                    async with (
                        ClientSession(ra, wa) as sess_a,
                        ClientSession(rb, wb) as sess_b,
                    ):
                        init_a = await sess_a.initialize()
                        init_b = await sess_b.initialize()
                        assert init_a.server_info.name == "AI Emotional Support MCP"
                        assert init_b.server_info.name == "AI Emotional Support MCP"

                        tools = await sess_a.list_tools()
                        assert len(tools.tools) == 9

                        resources = await sess_a.list_resources()
                        assert len(resources.resources) == 10

                        prompts = await sess_a.list_prompts()
                        assert len(prompts.prompts) == 12

                        status_res = await sess_a.call_tool(
                            "get_session_status", {"session_id": "http-s-a"}
                        )
                        assert not status_res.is_error

                        # User A sending as User A succeeds (synthetic crisis input avoids external AI call)
                        own_res = await sess_a.call_tool(
                            "send_support_message",
                            {
                                "user_id": user_a_id,
                                "session_id": "http-sess-a",
                                "message": "I want to end my life.",
                            },
                        )
                        own_payload = json.loads(own_res.content[0].text)
                        assert own_payload["status"] == "ok"
                        assert own_payload["safety_override"] is True

                        # User A attempting to impersonate User B is denied
                        impersonate_res = await sess_a.call_tool(
                            "send_support_message",
                            {
                                "user_id": user_b_id,
                                "session_id": "http-sess-b",
                                "message": "Hello",
                            },
                        )
                        impersonate_payload = json.loads(impersonate_res.content[0].text)
                        assert impersonate_payload["status"] == "forbidden"

                        # User B cannot access User A's session
                        cross_res = await sess_b.call_tool(
                            "send_support_message",
                            {
                                "user_id": user_b_id,
                                "session_id": "http-sess-a",
                                "message": "Hello",
                            },
                        )
                        cross_payload = json.loads(cross_res.content[0].text)
                        assert cross_payload["status"] == "forbidden"

        asyncio.run(_verify_clients())
    finally:
        proc.terminate()
        proc.wait(timeout=5)
