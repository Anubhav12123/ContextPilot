from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from contextpilot.indexing.ast_parser import detect_language
from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def check(
    file: str = typer.Argument(..., help="File to check against the codebase's extracted conventions."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path (must already be indexed)."),
) -> None:
    """Check whether a file follows the naming and error-handling
    conventions extracted from the rest of the codebase."""
    file_path = Path(file)
    if not file_path.exists():
        console.print(f"[red]File not found: {file}[/red]")
        raise typer.Exit(code=1)

    language = detect_language(str(file_path))
    if language is None:
        console.print(f"[yellow]Unsupported or unrecognized language for {file}[/yellow]")
        raise typer.Exit(code=1)

    repo_root = Path(path).resolve()
    pipeline = ContextPilotPipeline(repo_root)
    code = file_path.read_text(errors="replace")
    violations = pipeline.check_conventions(code, language)

    if not violations:
        console.print(f"[bold green]No convention violations found in {file}[/bold green]")
        return

    table = Table(title=f"Convention violations in {file}")
    table.add_column("Line")
    table.add_column("Category")
    table.add_column("Issue")
    for v in violations:
        table.add_row(str(v.line or "-"), v.convention.category.value, v.suggestion)
    console.print(table)
    raise typer.Exit(code=1)
