"""Routes a free-text query to the retriever best suited to answer it, then
always layers in general hybrid+reranked search results as supporting
context. Used by the RAG Q&A pipeline (CLI `ask`, REST `/ask`, MCP
`inject_context`) — the explicit single-purpose MCP tools
(`get_conventions`, `find_similar_bugs`, etc.) call their retrievers
directly and don't need this routing step.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from contextpilot.retrieval.architecture_retriever import ArchitectureRetriever
from contextpilot.retrieval.bug_retriever import BugRetriever
from contextpilot.retrieval.convention_retriever import ConventionRetriever
from contextpilot.retrieval.hybrid_retriever import HybridRetriever
from contextpilot.retrieval.reranker import CrossEncoderReranker
from contextpilot.retrieval.symbol_retriever import SymbolContext, SymbolRetriever
from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.types import ArchitectureEntry, BugPattern, Convention, GitCommit, SearchResult

_ARCHITECTURE_HINTS = re.compile(r"\bwhy\b|structur|architect|designed?\s+this\s+way|decision", re.IGNORECASE)
_BUG_HINTS = re.compile(r"\b(bug|error|exception|traceback|crash|fail(ed|ing|ure)?)\b", re.IGNORECASE)
_CONVENTION_HINTS = re.compile(r"\b(convention|naming|should\s+i\s+name|style\s+guide|pattern\s+for)\b", re.IGNORECASE)
_SYMBOL_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


@dataclass
class RoutedResult:
    intent: str
    general: list[SearchResult] = field(default_factory=list)
    conventions: list[Convention] = field(default_factory=list)
    architecture_docs: list[ArchitectureEntry] = field(default_factory=list)
    architecture_commits: list[GitCommit] = field(default_factory=list)
    bugs: list[tuple[BugPattern, float]] = field(default_factory=list)
    symbols: list[SymbolContext] = field(default_factory=list)


class QueryRouter:
    def __init__(
        self,
        store: SQLiteStore,
        hybrid: HybridRetriever,
        reranker: CrossEncoderReranker,
        symbol_retriever: SymbolRetriever,
        bug_retriever: BugRetriever,
        architecture_retriever: ArchitectureRetriever,
        convention_retriever: ConventionRetriever,
    ):
        self.store = store
        self.hybrid = hybrid
        self.reranker = reranker
        self.symbol_retriever = symbol_retriever
        self.bug_retriever = bug_retriever
        self.architecture_retriever = architecture_retriever
        self.convention_retriever = convention_retriever

    def _detect_known_symbol(self, query: str) -> str | None:
        for token in _SYMBOL_TOKEN.findall(query):
            if len(token) < 3:
                continue
            if self.store.find_symbol(token):
                return token
        return None

    def classify(self, query: str) -> str:
        if self._detect_known_symbol(query):
            return "symbol"
        if _BUG_HINTS.search(query):
            return "bug"
        if _ARCHITECTURE_HINTS.search(query):
            return "architecture"
        if _CONVENTION_HINTS.search(query):
            return "convention"
        return "general"

    def route(self, query: str, top_k: int = 5, dense_k: int = 50, sparse_k: int = 50, fusion_k: int = 20) -> RoutedResult:
        intent = self.classify(query)
        fused = self.hybrid.search(query, dense_k=dense_k, sparse_k=sparse_k, fusion_k=fusion_k)
        general = self.reranker.rerank(query, fused, top_k=top_k)

        result = RoutedResult(intent=intent, general=general)

        if intent == "symbol":
            symbol_name = self._detect_known_symbol(query)
            if symbol_name:
                result.symbols = self.symbol_retriever.retrieve(symbol_name)
        elif intent == "bug":
            result.bugs = self.bug_retriever.retrieve(error_message=query, code_snippet=None, k=top_k)
        elif intent == "architecture":
            module_guess = general[0].file_path if general else query
            docs, commits = self.architecture_retriever.retrieve(module_guess)
            result.architecture_docs = docs
            result.architecture_commits = commits
        elif intent == "convention":
            language = general[0].language if general else None
            result.conventions = self.convention_retriever.retrieve(query, language=language)

        return result
