from __future__ import annotations

from contextpilot.indexing.convention_extractor import extract_conventions
from contextpilot.types import CodeChunk, Symbol, SymbolKind


def _func(name: str) -> Symbol:
    return Symbol(name=name, kind=SymbolKind.FUNCTION, file_path="a.py", start_line=1, end_line=2, language="python")


def _class(name: str) -> Symbol:
    return Symbol(name=name, kind=SymbolKind.CLASS, file_path="a.py", start_line=1, end_line=2, language="python")


def _chunk(i: int, content: str, file_path: str = "a.py") -> CodeChunk:
    return CodeChunk(chunk_id=str(i), file_path=file_path, language="python", content=content, start_line=1, end_line=5, content_hash=str(i))


def test_naming_convention_requires_a_clear_majority():
    # 9 snake_case, 1 camelCase -> snake_case should win with ~0.9 confidence.
    symbols = [_func(f"do_thing_{i}") for i in range(9)] + [_func("doOtherThing")]
    conventions = extract_conventions(symbols, [], "python")
    naming = [c for c in conventions if c.category.value == "naming"]
    assert len(naming) == 1
    assert "snake_case" in naming[0].rule
    assert naming[0].sample_size == 10
    assert 0.85 <= naming[0].confidence <= 0.95


def test_no_convention_emitted_below_confidence_threshold():
    # An even split shouldn't produce a confident rule.
    symbols = [_func("do_thing") for _ in range(3)] + [_func("DoOtherThing") for _ in range(3)]
    conventions = extract_conventions(symbols, [], "python")
    naming = [c for c in conventions if c.category.value == "naming"]
    assert naming == []


def test_error_handling_convention_detected_from_real_code_patterns():
    symbols = []
    chunks = [
        _chunk(i, f"def fetch_{i}():\n    try:\n        return requests.get('x')\n    except Exception:\n        pass\n")
        for i in range(5)
    ]
    conventions = extract_conventions(symbols, chunks, "python")
    error_handling = [c for c in conventions if c.category.value == "error_handling"]
    assert len(error_handling) == 1
    assert "try/except" in error_handling[0].rule
    assert error_handling[0].sample_size == 5
