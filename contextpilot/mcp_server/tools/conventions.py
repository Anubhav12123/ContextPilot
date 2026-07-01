"""MCP tool: get_conventions — coding conventions extracted from the actual
codebase, for a given language/context.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_conventions(language: str, context: str = "") -> list[dict]:
        """Returns coding conventions extracted from the actual codebase
        (naming, error handling, logging, testing), each backed by real
        examples and a confidence score based on how consistently the
        pattern is followed.

        Args:
            language: Programming language, e.g. "python", "typescript".
            context: Optional free-text hint about what you're about to write
                (e.g. "naming a new function") — narrows to the relevant category.
        """
        pipeline = get_pipeline()
        conventions = pipeline.router.convention_retriever.retrieve(context or language, language=language)
        return [
            {
                "category": c.category.value,
                "rule": c.rule,
                "confidence": c.confidence,
                "sample_size": c.sample_size,
                "examples": c.examples,
            }
            for c in conventions
        ]
