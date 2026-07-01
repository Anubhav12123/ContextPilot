from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

from contextpilot.pipeline import ContextPilotPipeline

console = Console()


def index(
    path: str = typer.Argument(".", help="Path to the repository to index."),
    watch: bool = typer.Option(False, "--watch", help="Keep running and re-index on file save."),
) -> None:
    """Index a repository: parse its code, extract conventions, process git
    history, and build the local vector + symbol index."""
    repo_root = Path(path).resolve()
    if not repo_root.exists():
        console.print(f"[red]Path does not exist: {repo_root}[/red]")
        raise typer.Exit(code=1)

    pipeline = ContextPilotPipeline(repo_root)

    with console.status("[bold green]Indexing...") as status:
        def progress(msg: str) -> None:
            status.update(f"[bold green]{msg}")
            console.print(f"  [dim]{msg}[/dim]")

        stats = pipeline.engine.full_index(progress=progress)

    console.print()
    console.print(f"[bold green]Indexed {repo_root}[/bold green]")
    console.print(f"  files:        {stats.file_count}")
    console.print(f"  chunks:       {stats.chunk_count}")
    console.print(f"  symbols:      {stats.symbol_count}")
    console.print(f"  conventions:  {stats.convention_count}")
    console.print(f"  commits:      {stats.commit_count}")
    console.print(f"  bug patterns: {stats.bug_pattern_count}")

    if watch:
        from contextpilot.indexing.watcher import RepoWatcher

        console.print("\n[yellow]Watching for file changes (Ctrl+C to stop)...[/yellow]")

        def on_changed(paths: set[str]) -> None:
            console.print(f"[dim]re-indexing {len(paths)} changed file(s)...[/dim]")
            pipeline.engine.incremental_index(paths)

        RepoWatcher(repo_root, on_changed).run_forever()
