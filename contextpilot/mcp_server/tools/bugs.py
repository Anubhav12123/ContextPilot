"""MCP tool: find_similar_bugs — finds similar past bugs and their fixes
from git history.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def find_similar_bugs(error_message: str = "", code_snippet: str = "") -> list[dict]:
        """Finds similar past bugs and their fixes, extracted from git commit
        history (commits whose message mentions a fix/bug/error/revert).

        Args:
            error_message: An error message or exception text to match against.
            code_snippet: Alternatively, a code snippet suspected of having a known bug.
        """
        pipeline = get_pipeline()
        matches = pipeline.router.bug_retriever.retrieve(
            error_message or None, code_snippet or None, k=5
        )
        return [
            {
                "pattern": bug.pattern,
                "fix": bug.fix,
                "commit_hash": bug.commit_hash[:10] if bug.commit_hash else None,
                "file_path": bug.file_path,
                "similarity": round(score, 4),
            }
            for bug, score in matches
        ]
