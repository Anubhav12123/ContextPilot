"""ContextPilot CLI entry point (`pip install contextpilot` -> `contextpilot`)."""

from __future__ import annotations

import typer

from contextpilot import __version__
from contextpilot.cli.commands.architecture_cmd import architecture
from contextpilot.cli.commands.ask_cmd import ask
from contextpilot.cli.commands.check_cmd import check
from contextpilot.cli.commands.export_cmd import export
from contextpilot.cli.commands.index_cmd import index
from contextpilot.cli.commands.serve_cmd import serve
from contextpilot.cli.commands.similar_cmd import similar

app = typer.Typer(
    name="contextpilot",
    help="AI-powered codebase memory and intelligent context engine.",
    add_completion=True,
)

app.command()(index)
app.command()(ask)
app.command()(check)
app.command()(similar)
app.command()(architecture)
app.command()(serve)
app.command()(export)


@app.callback(invoke_without_command=True)
def main(version: bool = typer.Option(False, "--version", help="Show the version and exit.")) -> None:
    if version:
        typer.echo(f"contextpilot {__version__}")
        raise typer.Exit()


if __name__ == "__main__":
    app()
