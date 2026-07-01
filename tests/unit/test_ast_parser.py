from __future__ import annotations

from pathlib import Path

from contextpilot.indexing.ast_parser import detect_language, parse_file
from contextpilot.types import SymbolKind


def test_detect_language():
    assert detect_language("a.py") == "python"
    assert detect_language("a.ts") == "typescript"
    assert detect_language("a.rs") == "rust"
    assert detect_language("a.unknown") is None


def test_python_symbol_extraction(sample_repo: Path):
    parsed = parse_file(str(sample_repo / "greeter.py"))
    symbols = parsed.symbols()
    by_name = {s.name: s for s in symbols}

    assert "Greeter" in by_name
    assert by_name["Greeter"].kind == SymbolKind.CLASS
    assert by_name["Greeter"].docstring == "Greets people by name."

    assert "greet" in by_name
    assert by_name["greet"].kind == SymbolKind.METHOD
    assert by_name["greet"].parent == "Greeter"

    assert "standalone_add" in by_name
    assert by_name["standalone_add"].kind == SymbolKind.FUNCTION
    assert by_name["standalone_add"].parent is None


def test_typescript_symbol_extraction(sample_repo: Path):
    parsed = parse_file(str(sample_repo / "greeter.ts"))
    symbols = parsed.symbols()
    by_name = {s.name: s for s in symbols}

    assert by_name["Greeting"].kind == SymbolKind.INTERFACE
    assert by_name["Greeter"].kind == SymbolKind.CLASS
    assert by_name["greet"].parent == "Greeter"
    assert by_name["standaloneAdd"].kind == SymbolKind.FUNCTION


def test_chunk_boundaries_cover_whole_symbols(sample_repo: Path):
    parsed = parse_file(str(sample_repo / "greeter.py"))
    boundaries = parsed.chunk_boundaries()
    names = {b.symbol_name for b in boundaries}
    assert "Greeter" in names
    assert "standalone_add" in names
    assert "fetch_with_retry" in names
