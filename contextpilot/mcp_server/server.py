"""ContextPilot MCP server. Registers all 8 tools and serves them over
stdio (the transport every MCP client — Claude Code, Cursor, Continue.dev —
speaks out of the box).
"""

from __future__ import annotations

import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server import context
from contextpilot.mcp_server.tools import (
    architecture,
    bugs,
    check_conventions,
    conventions,
    inject_context,
    search,
    status,
    symbols,
)

INSTRUCTIONS = (
    "ContextPilot gives you permanent memory of this codebase: its naming and error-handling "
    "conventions, why modules are structured the way they are, bugs that have already been fixed, "
    "and full context for any symbol. Prefer these tools over guessing when the question is about "
    "*this* codebase specifically."
)


def build_server(repo_root: Path) -> FastMCP:
    context.configure(repo_root)
    mcp = FastMCP("contextpilot", instructions=INSTRUCTIONS)
    search.register(mcp)
    conventions.register(mcp)
    architecture.register(mcp)
    bugs.register(mcp)
    symbols.register(mcp)
    inject_context.register(mcp)
    check_conventions.register(mcp)
    status.register(mcp)
    return mcp


def run(repo_root: Path | None = None) -> None:
    mcp = build_server(repo_root or Path.cwd())
    mcp.run(transport="stdio")


if __name__ == "__main__":
    env_repo = os.environ.get("CONTEXTPILOT_REPO")
    run(Path(env_repo) if env_repo else None)
