"""MCP tool: get_symbol_context — full context for a function or class:
implementation, docstring, call sites, and change history.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline
from contextpilot.retrieval.symbol_retriever import SymbolRetriever


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_symbol_context(symbol_name: str) -> list[dict]:
        """Returns the full context for a function/class/method: its
        implementation, docstring, every call site found in the indexed
        codebase, and the git commits that changed its file.

        Args:
            symbol_name: The exact name of a function, method, or class.
        """
        pipeline = get_pipeline()
        retriever = SymbolRetriever(pipeline.store, pipeline.vector_store)
        contexts = retriever.retrieve(symbol_name)
        return [
            {
                "name": ctx.symbol.name,
                "kind": ctx.symbol.kind.value,
                "file_path": ctx.symbol.file_path,
                "start_line": ctx.symbol.start_line,
                "end_line": ctx.symbol.end_line,
                "signature": ctx.symbol.signature,
                "docstring": ctx.symbol.docstring,
                "implementation": ctx.implementation.content if ctx.implementation else None,
                "call_sites": [
                    {"file_path": cs.file_path, "start_line": cs.start_line, "content": cs.content}
                    for cs in ctx.call_sites
                ],
                "change_history": [
                    {"hash": c.commit_hash[:10], "message": c.message.splitlines()[0], "summary": c.summary}
                    for c in ctx.change_history
                ],
            }
            for ctx in contexts
        ]
