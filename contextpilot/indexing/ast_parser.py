"""tree-sitter wrapper: parses a source file and extracts symbols using the
appropriate per-language parser. This is the "universal parser" layer —
it knows nothing about Python vs Go, it just resolves a grammar and hands
the tree to the right `BaseLanguageParser` implementation.
"""

from __future__ import annotations

from pathlib import Path

from tree_sitter import Node, Parser
from tree_sitter_language_pack import get_language

from contextpilot.exceptions import ParseError, UnsupportedLanguageError
from contextpilot.indexing.languages.base import BaseLanguageParser
from contextpilot.indexing.languages.cpp import CppParser
from contextpilot.indexing.languages.go import GoParser
from contextpilot.indexing.languages.java import JavaParser
from contextpilot.indexing.languages.javascript import JavaScriptParser
from contextpilot.indexing.languages.python import PythonParser
from contextpilot.indexing.languages.rust import RustParser
from contextpilot.indexing.languages.typescript import TypeScriptParser
from contextpilot.types import ChunkBoundary, Symbol

# extension -> (tree-sitter grammar name, language parser class)
EXTENSION_MAP: dict[str, tuple[str, type[BaseLanguageParser]]] = {
    ".py": ("python", PythonParser),
    ".pyi": ("python", PythonParser),
    ".js": ("javascript", JavaScriptParser),
    ".jsx": ("javascript", JavaScriptParser),
    ".mjs": ("javascript", JavaScriptParser),
    ".cjs": ("javascript", JavaScriptParser),
    ".ts": ("typescript", TypeScriptParser),
    ".tsx": ("tsx", TypeScriptParser),
    ".go": ("go", GoParser),
    ".rs": ("rust", RustParser),
    ".java": ("java", JavaParser),
    ".c": ("c", CppParser),
    ".h": ("c", CppParser),
    ".cpp": ("cpp", CppParser),
    ".cc": ("cpp", CppParser),
    ".cxx": ("cpp", CppParser),
    ".hpp": ("cpp", CppParser),
}

SUPPORTED_LANGUAGES = sorted({grammar for grammar, _ in EXTENSION_MAP.values()})

_parser_cache: dict[str, Parser] = {}
_lang_instance_cache: dict[str, BaseLanguageParser] = {}


def detect_language(file_path: str) -> str | None:
    ext = Path(file_path).suffix.lower()
    entry = EXTENSION_MAP.get(ext)
    return entry[0] if entry else None


def _get_parser(grammar_name: str) -> Parser:
    if grammar_name not in _parser_cache:
        language = get_language(grammar_name)
        _parser_cache[grammar_name] = Parser(language)
    return _parser_cache[grammar_name]


def _get_language_impl(ext: str) -> BaseLanguageParser:
    entry = EXTENSION_MAP.get(ext)
    if entry is None:
        raise UnsupportedLanguageError(ext)
    grammar_name, cls = entry
    if grammar_name not in _lang_instance_cache:
        _lang_instance_cache[grammar_name] = cls()
    return _lang_instance_cache[grammar_name]


class ParsedFile:
    def __init__(self, file_path: str, language: str, source: bytes, root_node: Node, parser_impl: BaseLanguageParser):
        self.file_path = file_path
        self.language = language
        self.source = source
        self.root_node = root_node
        self._impl = parser_impl

    def symbols(self) -> list[Symbol]:
        return self._impl.extract_symbols(self.root_node, self.source, self.file_path)

    def chunk_boundaries(self) -> list[ChunkBoundary]:
        return self._impl.get_chunk_boundaries(self.root_node, self.source)


def parse_file(file_path: str) -> ParsedFile:
    ext = Path(file_path).suffix.lower()
    entry = EXTENSION_MAP.get(ext)
    if entry is None:
        raise UnsupportedLanguageError(ext)
    grammar_name, _cls = entry

    try:
        source = Path(file_path).read_bytes()
    except OSError as e:
        raise ParseError(file_path, str(e)) from e

    try:
        parser = _get_parser(grammar_name)
        tree = parser.parse(source)
    except Exception as e:  # tree-sitter raises plain Exception on grammar errors
        raise ParseError(file_path, str(e)) from e

    impl = _get_language_impl(ext)
    return ParsedFile(file_path, grammar_name, source, tree.root_node, impl)


_LANGUAGE_TO_EXT = {grammar: ext for ext, (grammar, _cls) in reversed(EXTENSION_MAP.items())}


def parse_source(source_code: str, language: str, file_path: str = "<snippet>") -> ParsedFile:
    """Parse an in-memory code snippet (not backed by a file on disk) —
    used for convention-checking ad hoc code, e.g. from the VS Code
    convention panel or `contextpilot check-conventions` on stdin.
    """
    ext = _LANGUAGE_TO_EXT.get(language)
    if ext is None:
        raise UnsupportedLanguageError(language)
    source = source_code.encode("utf-8")
    try:
        parser = _get_parser(language)
        tree = parser.parse(source)
    except Exception as e:
        raise ParseError(file_path, str(e)) from e
    impl = _get_language_impl(ext)
    return ParsedFile(file_path, language, source, tree.root_node, impl)
