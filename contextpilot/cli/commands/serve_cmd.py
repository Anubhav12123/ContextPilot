from __future__ import annotations

import os
from pathlib import Path

import typer
from rich.console import Console

console = Console()


def serve(
    mcp: bool = typer.Option(False, "--mcp", help="Serve the MCP server over stdio (for Claude Code, Cursor, etc.)."),
    api: bool = typer.Option(False, "--api", help="Serve the FastAPI REST backend."),
    port: int = typer.Option(8765, "--port", help="Port for --api mode."),
    host: str = typer.Option("127.0.0.1", "--host", help="Host for --api mode."),
    path: str = typer.Option(".", "--path", "-p", help="Repository path to serve."),
) -> None:
    """Start ContextPilot as an MCP server or a REST API server."""
    if mcp and api:
        console.print("[red]Pass either --mcp or --api, not both.[/red]")
        raise typer.Exit(code=1)
    if not mcp and not api:
        console.print("[red]Pass --mcp or --api to choose a transport.[/red]")
        raise typer.Exit(code=1)

    repo_root = Path(path).resolve()

    if mcp:
        from contextpilot.mcp_server.server import run

        run(repo_root)
    else:
        import uvicorn

        import contextpilot.api.dependencies as deps

        # Default `repo=.` on every REST endpoint should mean "the repo this
        # server was started for" — chdir so that resolves correctly even
        # when a client doesn't pass `repo` explicitly.
        os.chdir(repo_root)

        # Pre-warm the pipeline for the target repo so the first HTTP
        # request isn't the one paying for model loading.
        deps.get_pipeline(str(repo_root))
        console.print(f"[bold green]Serving ContextPilot API on http://{host}:{port}[/bold green] (repo: {repo_root})")
        uvicorn.run("contextpilot.api.main:app", host=host, port=port)
