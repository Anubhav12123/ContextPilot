"""Holds the single `ContextPilotPipeline` the MCP server's tools share.
The server always serves exactly one repo — the one it was started in (or
pointed at via `--repo`) — matching how an MCP client wires it up once per
workspace in its config file.
"""

from __future__ import annotations

from pathlib import Path

from contextpilot.pipeline import ContextPilotPipeline

_repo_root: Path | None = None
_pipeline: ContextPilotPipeline | None = None


def configure(repo_root: Path) -> None:
    global _repo_root, _pipeline
    _repo_root = repo_root.resolve()
    _pipeline = None  # force rebuild against the new root


def get_pipeline() -> ContextPilotPipeline:
    global _pipeline
    if _pipeline is None:
        root = _repo_root or Path.cwd()
        _pipeline = ContextPilotPipeline(root)
    return _pipeline
