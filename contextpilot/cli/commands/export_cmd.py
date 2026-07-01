from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def export(
    format: str = typer.Option("markdown", "--format", help="Output format: 'markdown' or 'json'."),
    output: str = typer.Option("codebase-report.md", "--output", "-o", help="Output file path."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path (must already be indexed)."),
) -> None:
    """Export the full index — stats, conventions, and recent bug patterns —
    as a shareable report."""
    repo_root = Path(path).resolve()
    pipeline = ContextPilotPipeline(repo_root)
    stats = pipeline.stats()
    conventions = pipeline.store.get_conventions()
    bugs = pipeline.store.all_bug_patterns()
    commits = pipeline.store.recent_commits(limit=10)

    if format == "json":
        payload = {
            "repo": str(repo_root),
            "stats": stats.model_dump(),
            "conventions": [c.model_dump() for c in conventions],
            "bug_patterns": [b.model_dump() for b in bugs],
            "recent_commits": [c.model_dump() for c in commits],
        }
        Path(output).write_text(json.dumps(payload, indent=2))
    else:
        lines = [
            f"# ContextPilot report — {repo_root.name}",
            "",
            f"- Files indexed: {stats.file_count}",
            f"- Code chunks: {stats.chunk_count}",
            f"- Symbols: {stats.symbol_count}",
            f"- Commits processed: {stats.commit_count}",
            f"- Bug patterns detected: {stats.bug_pattern_count}",
            "",
            "## Conventions",
            "",
        ]
        for c in conventions:
            lines.append(f"- **{c.category.value}** ({c.language}): {c.rule} — {c.confidence:.0%} confidence, n={c.sample_size}")
        lines += ["", "## Recent bug-fix patterns", ""]
        for b in bugs[:20]:
            lines.append(f"- {b.pattern} (`{(b.commit_hash or '')[:10]}`, {b.file_path})")
        lines += ["", "## Recent commits", ""]
        for commit in commits:
            lines.append(f"- `{commit.commit_hash[:10]}` {commit.summary or commit.message.splitlines()[0]}")
        Path(output).write_text("\n".join(lines))

    console.print(f"[bold green]Wrote report to {output}[/bold green]")
