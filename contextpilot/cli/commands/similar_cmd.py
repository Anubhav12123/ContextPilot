from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.syntax import Syntax

from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def similar(
    snippet: str = typer.Argument(..., help="A code pattern or description to find similar code for."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path (must already be indexed)."),
    k: int = typer.Option(5, "--k", "-k", help="Number of results."),
) -> None:
    """Find similar code patterns already in the codebase."""
    repo_root = Path(path).resolve()
    pipeline = ContextPilotPipeline(repo_root)
    results = pipeline.find_similar(snippet, k=k)

    if not results:
        console.print("[yellow]No similar code found.[/yellow]")
        return

    for r in results:
        console.print(f"\n[bold]{r.file_path}:{r.start_line}-{r.end_line}[/bold] (score={r.score:.3f})")
        console.print(Syntax(r.content[:600], r.language, theme="ansi_dark", line_numbers=False))
