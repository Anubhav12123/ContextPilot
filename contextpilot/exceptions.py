"""ContextPilot-specific exceptions. All inherit from ContextPilotError so
callers (CLI, API, MCP server) can catch broadly at the boundary and format
a clean message instead of leaking a stack trace to the end user.
"""


class ContextPilotError(Exception):
    """Base class for all ContextPilot errors."""


class IndexNotFoundError(ContextPilotError):
    """Raised when an operation requires an index that hasn't been built yet."""

    def __init__(self, path: str):
        super().__init__(
            f"No ContextPilot index found for '{path}'. Run `contextpilot index {path}` first."
        )
        self.path = path


class ParseError(ContextPilotError):
    """Raised when a source file cannot be parsed by tree-sitter."""

    def __init__(self, file_path: str, reason: str):
        super().__init__(f"Failed to parse '{file_path}': {reason}")
        self.file_path = file_path
        self.reason = reason


class EmbeddingError(ContextPilotError):
    """Raised when the configured embedding backend fails."""

    def __init__(self, backend: str, reason: str):
        super().__init__(f"Embedding backend '{backend}' failed: {reason}")
        self.backend = backend
        self.reason = reason


class UnsupportedLanguageError(ContextPilotError):
    def __init__(self, language: str):
        super().__init__(f"No language parser registered for '{language}'")
        self.language = language


class MCPConnectionError(ContextPilotError):
    """Raised when the MCP server cannot be reached or fails to respond."""


class ConfigError(ContextPilotError):
    """Raised for invalid or missing ContextPilot configuration."""
