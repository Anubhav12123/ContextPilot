from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from contextpilot.exceptions import ContextPilotError
from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def ask(
    question: str = typer.Argument(..., help="Natural-language question about the codebase."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path (must already be indexed)."),
) -> None:
    """Ask a natural-language question about the codebase, grounded in the
    actual indexed code, git history, and docs."""
    repo_root = Path(path).resolve()
    pipeline = ContextPilotPipeline(repo_root)

    try:
        with console.status("[bold green]Thinking..."):
            answer = pipeline.ask(question)
    except ContextPilotError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(code=1) from e

    console.print(Panel(Markdown(answer.answer), title="Answer", border_style="green"))
    if answer.sources:
        console.print("\n[bold]Sources:[/bold]")
        for s in answer.sources[:5]:
            label = f"{s.file_path}:{s.start_line}-{s.end_line}"
            if s.symbol_name:
                label += f" ({s.symbol_name})"
            console.print(f"  - {label}")
