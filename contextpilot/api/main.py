"""FastAPI app factory. Serves the VS Code extension, the CLI, and any
other HTTP client with the same retrieval pipeline the MCP server uses.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from contextpilot import __version__
from contextpilot.api.routers import architecture, ask, conventions, index, search, symbols
from contextpilot.exceptions import ContextPilotError


def create_app() -> FastAPI:
    app = FastAPI(
        title="ContextPilot API",
        version=__version__,
        description="REST backend for the ContextPilot VS Code extension and CLI.",
    )

    # The VS Code webview runs on the `vscode-webview://` origin; CORS is
    # wide open here because this server only ever binds to localhost.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(index.router)
    app.include_router(search.router)
    app.include_router(ask.router)
    app.include_router(conventions.router)
    app.include_router(architecture.router)
    app.include_router(symbols.router)

    @app.exception_handler(ContextPilotError)
    def handle_contextpilot_error(_request, exc: ContextPilotError):
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
