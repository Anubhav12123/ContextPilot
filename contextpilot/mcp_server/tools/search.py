"""MCP tool: search_codebase — semantic search over the indexed codebase."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def search_codebase(query: str, k: int = 5) -> list[dict]:
        """Semantic search over the indexed codebase. Returns the most
        relevant code chunks with file paths and line numbers, ranked by a
        hybrid dense+BM25 retrieval pipeline with cross-encoder reranking.

        Args:
            query: Natural language or code-like search query.
            k: Number of results to return (default 5).
        """
        results = get_pipeline().search(query, k=k)
        return [
            {
                "file_path": r.file_path,
                "start_line": r.start_line,
                "end_line": r.end_line,
                "symbol_name": r.symbol_name,
                "language": r.language,
                "score": round(r.score, 4),
                "content": r.content,
            }
            for r in results
        ]
