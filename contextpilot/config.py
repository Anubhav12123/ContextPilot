"""Configuration for ContextPilot.

Two layers, cheapest override wins:
1. `~/.contextpilot/config.toml` — user-wide defaults (embedding backend,
   API keys, global ignore patterns).
2. Environment variables (`CONTEXTPILOT_*`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`)
   — override the TOML file, matching the `.env.example` at the repo root.

Per-repo index data (ChromaDB + SQLite) lives in `<repo_root>/.contextpilot/`,
analogous to `.git/` — so each repo's index travels with the repo and is
trivially `.gitignore`-able.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import toml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

GLOBAL_CONFIG_DIR = Path.home() / ".contextpilot"
GLOBAL_CONFIG_FILE = GLOBAL_CONFIG_DIR / "config.toml"

REPO_DATA_DIRNAME = ".contextpilot"
CHROMA_SUBDIR = "chroma"
SQLITE_FILENAME = "index.db"
DEFAULT_IGNORE_PATTERNS = [
    ".git",
    ".contextpilot",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "*.min.js",
    "*.lock",
]


def _load_toml_defaults() -> dict:
    if GLOBAL_CONFIG_FILE.exists():
        try:
            return toml.load(GLOBAL_CONFIG_FILE)
        except toml.TomlDecodeError:
            return {}
    return {}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CONTEXTPILOT_", extra="ignore")

    embedding_backend: str = Field(
        default="local", description="'local' (sentence-transformers), 'ollama', or 'openai'"
    )
    local_embedding_model: str = "all-MiniLM-L6-v2"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "nomic-embed-text"
    openai_embedding_model: str = "text-embedding-3-small"

    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    dense_top_k: int = 50
    sparse_top_k: int = 50
    fusion_top_k: int = 20
    mcp_result_k: int = 5
    qa_result_k: int = 10

    max_context_tokens: int = 6000
    convention_sample_size: int = 50

    ignore_patterns: list[str] = Field(default_factory=lambda: list(DEFAULT_IGNORE_PATTERNS))

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    api_port: int = 8765

    @classmethod
    def load(cls) -> Settings:
        toml_defaults = _load_toml_defaults()
        flat: dict = {}
        for section in ("embedding", "retrieval", "index"):
            flat.update(toml_defaults.get(section, {}))
        flat.update({k: v for k, v in toml_defaults.items() if not isinstance(v, dict)})
        # Environment variables (via BaseSettings) take precedence over TOML.
        return cls(**flat)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.load()


def repo_data_dir(repo_root: Path) -> Path:
    return repo_root / REPO_DATA_DIRNAME


def chroma_dir(repo_root: Path) -> Path:
    return repo_data_dir(repo_root) / CHROMA_SUBDIR


def sqlite_path(repo_root: Path) -> Path:
    return repo_data_dir(repo_root) / SQLITE_FILENAME


def ensure_repo_data_dir(repo_root: Path) -> Path:
    data_dir = repo_data_dir(repo_root)
    (data_dir / CHROMA_SUBDIR).mkdir(parents=True, exist_ok=True)
    gitignore = data_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n")
    return data_dir


def load_repo_ignore_patterns(repo_root: Path) -> list[str]:
    patterns = list(get_settings().ignore_patterns)
    cp_ignore = repo_root / ".contextpilotignore"
    if cp_ignore.exists():
        patterns += [
            line.strip()
            for line in cp_ignore.read_text().splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
    return patterns
