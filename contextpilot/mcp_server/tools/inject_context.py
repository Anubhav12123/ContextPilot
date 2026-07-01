"""MCP tool: inject_context — selects and returns the most relevant context
for a task, fitting within a token budget. This is what eliminates the
manual "paste the right files into the prompt" tax.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def inject_context(task_description: str, max_tokens: int = 6000) -> dict:
        """Selects and assembles the most relevant context for a coding task,
        fitting within a token budget, so you don't have to manually find and
        paste the right files.

        Args:
            task_description: What you're about to do, e.g. "add rate limiting to the API client".
            max_tokens: Approximate token budget for the returned context bundle.
        """
        bundle = get_pipeline().inject_context(task_description, max_tokens=max_tokens)
        return {
            "context": bundle.text,
            "estimated_tokens": bundle.estimated_tokens,
            "sources": [{"file_path": s.file_path, "start_line": s.start_line, "end_line": s.end_line} for s in bundle.sources],
        }
