"""Git history processing: turns `git log` into structured `GitCommit` and
`BugPattern` rows. Diff summarization uses the LLM client when configured
(one sentence per commit); with no API key configured it falls back to the
commit message's own first line — real data either way, never fabricated.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from contextpilot.llm import get_llm_client
from contextpilot.types import BugPattern, GitCommit

if TYPE_CHECKING:
    from git import Repo

# `gitpython` probes for the `git` binary at import time and raises
# ImportError immediately if it isn't found. Importing it lazily (only when
# a GitProcessor is actually constructed) means the rest of ContextPilot —
# indexing, retrieval, MCP tools that never touch git history — keeps
# working even in an environment without git installed (e.g. a minimal
# container image that forgot to install it).

_BUG_KEYWORDS = re.compile(r"\b(fix(e[sd])?|bug|error|crash|revert|patch|regression|broken)\b", re.IGNORECASE)

_SUMMARY_PROMPT = """Summarize the following git commit in exactly one sentence, \
focused on *what changed and why* (not "this commit..."). Be concrete.

Commit message: {message}

Diff (truncated):
{diff}
"""


class GitProcessor:
    def __init__(self, repo_root: Path):
        try:
            import git
        except ImportError as e:
            raise ValueError("the `git` executable is not installed or not on PATH") from e

        self._git = git
        try:
            self.repo: Repo = git.Repo(repo_root)
        except git.InvalidGitRepositoryError as e:
            raise ValueError(f"{repo_root} is not a git repository") from e
        self._llm = get_llm_client()

    def is_available(self) -> bool:
        try:
            _ = self.repo.head.commit
            return True
        except (ValueError, self._git.GitCommandError):
            return False

    def iter_commits(self, limit: int = 500, skip_hashes: set[str] | None = None) -> Iterator[GitCommit]:
        skip_hashes = skip_hashes or set()
        if not self.is_available():
            return
        for commit in self.repo.iter_commits(max_count=limit):
            if commit.hexsha in skip_hashes:
                continue
            yield self._to_git_commit(commit)

    def _to_git_commit(self, commit) -> GitCommit:
        try:
            files_changed = list(commit.stats.files.keys())
        except Exception:
            files_changed = []

        diff_preview = self._safe_diff_preview(commit)
        message = commit.message.strip()
        summary = self._summarize(message, diff_preview)

        return GitCommit(
            commit_hash=commit.hexsha,
            message=message,
            author=str(commit.author),
            timestamp=commit.committed_date,
            files_changed=files_changed,
            diff_preview=diff_preview[:500],
            summary=summary,
        )

    def _safe_diff_preview(self, commit) -> str:
        try:
            if commit.parents:
                diff = commit.parents[0].diff(commit, create_patch=True)
            else:
                diff = commit.diff(self.repo.git.hash_object, create_patch=True)
            return "\n".join(d.diff.decode("utf-8", errors="replace") for d in diff[:3])
        except Exception:
            return ""

    def _summarize(self, message: str, diff_preview: str) -> str:
        first_line = message.splitlines()[0] if message else ""
        if self._llm is None or not diff_preview.strip():
            return first_line
        try:
            return self._llm.complete(
                _SUMMARY_PROMPT.format(message=first_line, diff=diff_preview[:1500]), max_tokens=100
            )
        except Exception:
            return first_line

    def detect_bug_patterns(self, commits: list[GitCommit]) -> list[BugPattern]:
        patterns: list[BugPattern] = []
        for commit in commits:
            if not _BUG_KEYWORDS.search(commit.message):
                continue
            first_file = commit.files_changed[0] if commit.files_changed else None
            language = None
            if first_file:
                from contextpilot.indexing.ast_parser import detect_language

                language = detect_language(first_file)
            patterns.append(
                BugPattern(
                    pattern=commit.summary or commit.message.splitlines()[0],
                    fix=commit.message.strip(),
                    commit_hash=commit.commit_hash,
                    file_path=first_file,
                    language=language,
                    chunk_id=None,
                )
            )
        return patterns
