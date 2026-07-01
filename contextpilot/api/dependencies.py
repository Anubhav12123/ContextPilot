"""Resolves a `ContextPilotPipeline` per repo path, cached so repeated
requests against the same workspace (the common case — the VS Code
extension always points at the open folder) reuse the loaded models and
warm embedding cache instead of rebuilding them per request.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from contextpilot.pipeline import ContextPilotPipeline


@lru_cache(maxsize=8)
def _cached_pipeline(resolved_path: str) -> ContextPilotPipeline:
    return ContextPilotPipeline(Path(resolved_path))


def get_pipeline(repo: str = ".") -> ContextPilotPipeline:
    resolved = str(Path(repo).resolve())
    return _cached_pipeline(resolved)
