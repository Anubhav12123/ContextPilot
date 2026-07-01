"""MCP tool: check_conventions — checks a code snippet against conventions
extracted from the rest of the codebase.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def check_conventions(code: str, language: str) -> list[dict]:
        """Checks whether a code snippet follows the naming and error-handling
        conventions observed elsewhere in this codebase, and suggests fixes.

        Args:
            code: The code snippet to check.
            language: Its programming language, e.g. "python".
        """
        violations = get_pipeline().check_conventions(code, language)
        return [
            {
                "category": v.convention.category.value,
                "rule": v.convention.rule,
                "line": v.line,
                "excerpt": v.excerpt,
                "suggestion": v.suggestion,
            }
            for v in violations
        ]
