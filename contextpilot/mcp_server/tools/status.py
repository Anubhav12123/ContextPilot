"""MCP tool: index_status — indexing status and statistics."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def index_status() -> dict:
        """Returns indexing status and statistics for the current repo:
        file count, chunk count, symbol count, last indexed time, and index
        health.
        """
        stats = get_pipeline().stats()
        return stats.model_dump()
