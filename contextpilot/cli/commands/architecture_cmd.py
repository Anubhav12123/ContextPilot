from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def architecture(
    module: str = typer.Argument(..., help="File or module path to explain, e.g. src/auth/."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path (must already be indexed)."),
) -> None:
    """Explain why a module or file is structured the way it is, using
    indexed docs and git history."""
    repo_root = Path(path).resolve()
    pipeline = ContextPilotPipeline(repo_root)
    docs, commits = pipeline.router.architecture_retriever.retrieve(module)

    if not docs and not commits:
        console.print(f"[yellow]No architecture context found for '{module}'.[/yellow]")
        return

    if docs:
        console.print("[bold]Documentation:[/bold]")
        for d in docs[:5]:
            console.print(f"  [{d.source}] {d.file_or_module}: {d.text[:200]}")

    if commits:
        console.print("\n[bold]Related commits:[/bold]")
        for c in commits[:10]:
            console.print(f"  {c.commit_hash[:10]}  {c.summary or c.message.splitlines()[0]}")
