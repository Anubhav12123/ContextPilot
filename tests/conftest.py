from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

PYTHON_FIXTURE = '''\
"""A tiny sample module used across tests."""
import os


class Greeter:
    """Greets people by name."""

    def __init__(self, name: str):
        self.name = name

    def greet(self) -> str:
        """Return a friendly greeting."""
        return f"Hello, {self.name}"

    def farewell(self) -> str:
        return f"Goodbye, {self.name}"


def standalone_add(x, y=1):
    """Add two numbers."""
    return x + y


def fetch_with_retry(url):
    try:
        return os.popen(f"curl {url}").read()
    except OSError as e:
        import logging

        logging.error("fetch failed: %s", e)
        raise
'''

TS_FIXTURE = """\
export interface Greeting {
  text: string;
}

export class Greeter {
  greet(name: string): Greeting {
    return { text: `Hello, ${name}` };
  }
}

export function standaloneAdd(x: number, y: number): number {
  return x + y;
}
"""


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    """A minimal real git repo with a couple of commits, used by indexing
    and integration tests instead of relying on cloning a real OSS repo
    (keeps the unit test suite offline and fast).
    """
    repo = tmp_path / "sample_repo"
    repo.mkdir()
    (repo / "greeter.py").write_text(PYTHON_FIXTURE)
    (repo / "greeter.ts").write_text(TS_FIXTURE)
    (repo / "README.md").write_text("# Sample Repo\n\n## Architecture\n\nThis repo greets people.\n")

    def run(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    run("init", "-q")
    run("config", "user.email", "test@example.com")
    run("config", "user.name", "Test")
    run("add", ".")
    run("commit", "-q", "-m", "Initial commit: add Greeter")

    (repo / "greeter.py").write_text(PYTHON_FIXTURE.replace("Goodbye", "See you later"))
    run("add", ".")
    run("commit", "-q", "-m", "Fix farewell message wording bug")

    return repo
