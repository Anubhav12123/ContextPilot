"""Direct symbol lookup: full implementation, every call site found in the
indexed corpus, and every commit that touched the defining file. This is
the "give me everything about this function" retriever, used both for
direct name queries and as the backing for the VS Code hover provider.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.storage.vector_store import VectorStore
from contextpilot.types import GitCommit, SearchResult, Symbol


@dataclass
class SymbolContext:
    symbol: Symbol
    implementation: SearchResult | None
    call_sites: list[SearchResult] = field(default_factory=list)
    change_history: list[GitCommit] = field(default_factory=list)


class SymbolRetriever:
    def __init__(self, store: SQLiteStore, vector_store: VectorStore):
        self.store = store
        self.vector_store = vector_store

    def retrieve(self, symbol_name: str, max_call_sites: int = 10) -> list[SymbolContext]:
        matches = self.store.find_symbol_with_chunk_ids(symbol_name)
        results = []
        for symbol, chunk_id in matches:
            implementation = self.vector_store.get_by_id(chunk_id) if chunk_id else None
            call_sites = self._find_call_sites(symbol_name, exclude_file=symbol.file_path, limit=max_call_sites)
            history = self.store.commits_touching(symbol.file_path, limit=10)
            results.append(
                SymbolContext(symbol=symbol, implementation=implementation, call_sites=call_sites, change_history=history)
            )
        return results

    def _find_call_sites(self, symbol_name: str, exclude_file: str, limit: int) -> list[SearchResult]:
        pattern = re.compile(rf"\b{re.escape(symbol_name)}\s*\(")
        hits = []
        for chunk in self.vector_store.get_all_documents():
            if chunk.symbol_name == symbol_name:
                continue  # skip the definition itself
            if pattern.search(chunk.content):
                hits.append(chunk.model_copy(update={"retriever": "call_site"}))
                if len(hits) >= limit:
                    break
        return hits
