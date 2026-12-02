"""Dedicated Streamable HTTP MCP server entry point (preserves STDIO server.py)."""

import os

import uvicorn

from ai_emotional_support_mcp.api.main import app


def main() -> None:
    """Run the authenticated FastAPI + Streamable HTTP MCP server."""
    host = os.getenv("MCP_HTTP_HOST", "127.0.0.1")
    port = int(os.getenv("MCP_HTTP_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
