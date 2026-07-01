"""Abstract base for per-language symbol extraction.

Tree-sitter gives every language the same kind of tree, but the *shape* of
that tree differs (a Python `function_definition` node isn't a TypeScript
`function_declaration` node). Each language subclass encodes just the
node-type mapping; the traversal and chunk assembly logic is written once in
`ast_parser.py` and `chunker.py`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from tree_sitter import Node

from contextpilot.types import ChunkBoundary, Symbol


class BaseLanguageParser(ABC):
    """Subclass this for each supported language. See CONTRIBUTING.md."""

    language_name: str

    #: tree-sitter node type -> Symbol kind, e.g. {"function_definition": SymbolKind.FUNCTION}
    symbol_node_types: dict[str, str]

    @abstractmethod
    def extract_symbols(self, tree_root: Node, source: bytes, file_path: str) -> list[Symbol]:
        """Walk the tree and return every function/class/method symbol."""

    @abstractmethod
    def get_chunk_boundaries(self, tree_root: Node, source: bytes) -> list[ChunkBoundary]:
        """Return the line/byte ranges that should each become one chunk."""

    def detect_conventions(self, symbols: list[Symbol]) -> list[str]:
        """Optional: language-specific heuristic hints for the convention
        extractor (e.g. "functions use snake_case"). The LLM-powered
        extractor in `convention_extractor.py` does the heavy lifting; this
        is a cheap pre-filter that works even with zero API calls.
        """
        return []

    @staticmethod
    def _node_text(node: Node, source: bytes) -> str:
        return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

    @staticmethod
    def _find_child_by_field(node: Node, field_name: str) -> Node | None:
        return node.child_by_field_name(field_name)
