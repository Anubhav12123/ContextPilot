"""Shared data models used across the indexing, storage, retrieval, MCP, API,
and CLI layers. Keeping these in one module avoids each layer inventing its
own shape for the same concept (a code chunk, a search hit, etc.).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SymbolKind(str, Enum):
    FUNCTION = "function"
    METHOD = "method"
    CLASS = "class"
    INTERFACE = "interface"
    VARIABLE = "variable"
    MODULE = "module"


class Symbol(BaseModel):
    """A single extracted code symbol (function, class, etc.) from an AST."""

    name: str
    kind: SymbolKind
    file_path: str
    start_line: int
    end_line: int
    signature: str | None = None
    docstring: str | None = None
    language: str
    parent: str | None = None  # enclosing class/module name, if any


class ChunkBoundary(BaseModel):
    """A byte/line range that should become one semantic chunk."""

    start_line: int
    end_line: int
    start_byte: int
    end_byte: int
    symbol_name: str | None = None
    symbol_kind: SymbolKind | None = None


class CodeChunk(BaseModel):
    """One semantically complete unit of code (a function, class, or
    module-level block) that gets embedded and stored in the vector index.
    """

    chunk_id: str
    file_path: str
    language: str
    content: str
    start_line: int
    end_line: int
    symbol_name: str | None = None
    symbol_kind: SymbolKind | None = None
    content_hash: str = Field(description="sha256 of `content`, used for cache lookups")


class SearchResult(BaseModel):
    """A single retrieval hit, returned from any retriever."""

    chunk_id: str
    file_path: str
    content: str
    start_line: int
    end_line: int
    language: str
    score: float
    retriever: str = Field(description="which retriever produced this result, e.g. 'dense', 'bm25', 'fused', 'reranked'")
    symbol_name: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConventionCategory(str, Enum):
    NAMING = "naming"
    ERROR_HANDLING = "error_handling"
    LOGGING = "logging"
    TESTING = "testing"


class Convention(BaseModel):
    """A convention rule extracted from the codebase, with supporting
    examples so the AI (and the user) can see *why* the rule was inferred.
    """

    category: ConventionCategory
    language: str
    rule: str
    examples: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    sample_size: int = Field(default=0, description="number of functions/files the rule was derived from")


class ConventionViolation(BaseModel):
    convention: Convention
    line: int | None = None
    excerpt: str
    suggestion: str


class GitCommit(BaseModel):
    commit_hash: str
    message: str
    author: str
    timestamp: float
    files_changed: list[str] = Field(default_factory=list)
    diff_preview: str = ""
    summary: str | None = None


class ArchitectureEntry(BaseModel):
    """One piece of architectural context tied to a file/module — derived
    from PR descriptions, commit messages, or doc comments.
    """

    file_or_module: str
    source: str = Field(description="'commit', 'pr', 'readme', or 'docstring'")
    text: str
    commit_hash: str | None = None
    timestamp: float | None = None


class BugPattern(BaseModel):
    pattern: str
    fix: str
    commit_hash: str | None = None
    file_path: str | None = None
    language: str | None = None
    chunk_id: str | None = None


class IndexStats(BaseModel):
    file_count: int
    chunk_count: int
    symbol_count: int
    convention_count: int
    commit_count: int
    bug_pattern_count: int
    last_indexed_at: float | None = None
    index_health: str = "unknown"


class AskAnswer(BaseModel):
    """Grounded answer returned from the RAG Q&A pipeline."""

    answer: str
    sources: list[SearchResult]
    query: str
