"""Specialized retriever for "why is X structured this way?" queries.
Combines indexed documentation sections (README/docs headings) with the git
commits that touched the file/module in question — the two places
architectural rationale actually lives.
"""

from __future__ import annotations

from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.types import ArchitectureEntry, GitCommit


class ArchitectureRetriever:
    def __init__(self, store: SQLiteStore):
        self.store = store

    def retrieve(self, module_or_file: str, limit: int = 10) -> tuple[list[ArchitectureEntry], list[GitCommit]]:
        docs = self.store.architecture_for(module_or_file)[:limit]
        commits = self.store.commits_touching(module_or_file, limit=limit)
        return docs, commits
