"""MCP tool: get_architecture_decision — explains why something is built a
certain way, from indexed docs and the git commits that touched it.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from contextpilot.mcp_server.context import get_pipeline


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    def get_architecture_decision(module_or_file_path: str) -> dict:
        """Explains why a module or file is structured the way it is, using
        indexed README/doc sections and the git commit history for that path.

        Args:
            module_or_file_path: A file path or module name, e.g. "src/auth/" or "sessions.py".
        """
        pipeline = get_pipeline()
        docs, commits = pipeline.router.architecture_retriever.retrieve(module_or_file_path)
        return {
            "documentation": [{"heading": d.file_or_module, "source": d.source, "text": d.text} for d in docs],
            "commits": [
                {
                    "hash": c.commit_hash[:10],
                    "message": c.message.splitlines()[0],
                    "summary": c.summary,
                    "author": c.author,
                    "files_changed": c.files_changed,
                }
                for c in commits
            ],
        }
