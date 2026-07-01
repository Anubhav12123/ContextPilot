from __future__ import annotations

from pathlib import Path

from contextpilot.indexing.ast_parser import parse_file
from contextpilot.indexing.chunker import chunk_file, trim_to_token_budget


def test_semantic_chunking_preserves_function_boundaries(sample_repo: Path):
    parsed = parse_file(str(sample_repo / "greeter.py"))
    chunks = chunk_file(parsed, "greeter.py")

    by_symbol = {c.symbol_name: c for c in chunks if c.symbol_name}
    assert "Greeter" in by_symbol
    assert "standalone_add" in by_symbol
    assert "fetch_with_retry" in by_symbol

    # The Greeter chunk must contain the *entire* class body, not a partial
    # fragment — this is the core claim behind semantic chunking.
    greeter_chunk = by_symbol["Greeter"]
    assert "def __init__" in greeter_chunk.content
    assert "def greet" in greeter_chunk.content
    assert "def farewell" in greeter_chunk.content

    # No chunk should bleed into another symbol's code.
    add_chunk = by_symbol["standalone_add"]
    assert "def fetch_with_retry" not in add_chunk.content


def test_chunks_have_stable_deterministic_ids(sample_repo: Path):
    parsed = parse_file(str(sample_repo / "greeter.py"))
    chunks_a = chunk_file(parsed, "greeter.py")
    chunks_b = chunk_file(parsed, "greeter.py")
    assert [c.chunk_id for c in chunks_a] == [c.chunk_id for c in chunks_b]


def test_trim_to_token_budget_respects_budget():
    long_text = "x" * 10000
    trimmed = trim_to_token_budget(long_text, max_tokens=100)
    assert len(trimmed) <= 100 * 4 + len("\n# ... [truncated to fit context budget] ...")
    assert "truncated" in trimmed

    short_text = "short"
    assert trim_to_token_budget(short_text, max_tokens=100) == short_text
