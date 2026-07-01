"""Gitignore-aware repo traversal. Uses the same PathSpec matching semantics
as git itself (via the `pathspec` library, gitwildmatch syntax) so a file
excluded by `.gitignore` is also excluded from the index — nobody wants
their `node_modules` or `dist` folder embedded and searched.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pathspec

from contextpilot.config import load_repo_ignore_patterns
from contextpilot.indexing.ast_parser import detect_language


@dataclass
class DiscoveredFile:
    path: str  # absolute path, string form
    relative_path: str
    language: str | None


def _load_gitignore_spec(repo_root: Path) -> pathspec.PathSpec:
    lines: list[str] = []
    gitignore = repo_root / ".gitignore"
    if gitignore.exists():
        lines.extend(gitignore.read_text(errors="replace").splitlines())
    lines.extend(load_repo_ignore_patterns(repo_root))
    return pathspec.PathSpec.from_lines("gitignore", lines)


def discover_files(repo_root: Path, only_supported_languages: bool = True) -> list[DiscoveredFile]:
    """Walk `repo_root`, respecting `.gitignore` + `.contextpilotignore` +
    built-in default ignores. Returns one entry per file, with its detected
    language (None if unsupported and `only_supported_languages` is False).
    """
    repo_root = repo_root.resolve()
    spec = _load_gitignore_spec(repo_root)

    discovered: list[DiscoveredFile] = []
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root)
        rel_str = rel.as_posix()
        if spec.match_file(rel_str):
            continue
        language = detect_language(str(path))
        if only_supported_languages and language is None:
            continue
        discovered.append(DiscoveredFile(path=str(path), relative_path=rel_str, language=language))
    return discovered
