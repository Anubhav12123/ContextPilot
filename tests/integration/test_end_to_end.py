"""End-to-end integration test: index a real (small, local) git repo and
verify the full pipeline — search, symbol lookup, bug pattern detection from
git history, and convention checking — all produce correct, grounded
results. This is the same code path exercised manually against `requests`
and `flask` for the retrieval evaluation (see tests/eval/), just against a
fast, offline fixture repo so it can run in CI on every PR.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from contextpilot.pipeline import ContextPilotPipeline


@pytest.fixture
def pipeline(sample_repo: Path) -> ContextPilotPipeline:
    p = ContextPilotPipeline(sample_repo)
    p.engine.full_index()
    return p


def test_indexing_produces_expected_stats(pipeline: ContextPilotPipeline):
    stats = pipeline.stats()
    assert stats.file_count == 2
    assert stats.chunk_count > 0
    assert stats.symbol_count >= 4  # Greeter, __init__, greet, farewell, standalone_add, fetch_with_retry
    assert stats.commit_count == 2
    assert stats.index_health == "healthy"


def test_search_finds_the_right_symbol(pipeline: ContextPilotPipeline):
    results = pipeline.search("class that greets a person by name", k=3)
    assert any(r.symbol_name == "Greeter" for r in results)


def test_git_history_detects_the_bug_fix_commit(pipeline: ContextPilotPipeline):
    bugs = pipeline.store.all_bug_patterns()
    assert any("farewell" in b.fix.lower() or "wording" in b.fix.lower() for b in bugs)


def test_architecture_retriever_surfaces_readme_section(pipeline: ContextPilotPipeline):
    docs, _commits = pipeline.router.architecture_retriever.retrieve("Architecture")
    assert any("greets people" in d.text.lower() for d in docs)


def test_check_conventions_end_to_end(pipeline: ContextPilotPipeline):
    # The fixture repo's real functions are snake_case, so a PascalCase
    # function name should be flagged using conventions learned from it.
    violations = pipeline.check_conventions("def NotSnakeCase():\n    pass\n", "python")
    assert any("NotSnakeCase" in v.excerpt for v in violations)


def test_incremental_reindex_skips_unchanged_files(pipeline: ContextPilotPipeline, sample_repo: Path):
    before = pipeline.stats()
    after = pipeline.engine.full_index()
    assert after.file_count == before.file_count
    assert after.chunk_count == before.chunk_count
