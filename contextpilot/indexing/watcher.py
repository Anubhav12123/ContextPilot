"""Filesystem watcher: triggers incremental re-indexing on file save instead
of requiring a manual `contextpilot index` after every change.
"""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from contextpilot.config import REPO_DATA_DIRNAME


class _DebouncedHandler(FileSystemEventHandler):
    """Coalesces bursts of file events (e.g. a git checkout touching 200
    files) into a single re-index call per settle window.
    """

    def __init__(self, on_changed: Callable[[set[str]], None], debounce_seconds: float = 1.5):
        self._on_changed = on_changed
        self._debounce_seconds = debounce_seconds
        self._pending: set[str] = set()
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None

    def _should_ignore(self, path: str) -> bool:
        return REPO_DATA_DIRNAME in Path(path).parts or ".git" in Path(path).parts

    def _schedule_flush(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
        self._timer = threading.Timer(self._debounce_seconds, self._flush)
        self._timer.daemon = True
        self._timer.start()

    def _flush(self) -> None:
        with self._lock:
            paths, self._pending = self._pending, set()
        if paths:
            self._on_changed(paths)

    def _record(self, path: str) -> None:
        if self._should_ignore(path):
            return
        with self._lock:
            self._pending.add(path)
        self._schedule_flush()

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._record(os.fsdecode(event.src_path))

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._record(os.fsdecode(event.src_path))

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._record(os.fsdecode(event.dest_path))


class RepoWatcher:
    def __init__(self, repo_root: Path, on_changed: Callable[[set[str]], None]):
        self.repo_root = repo_root
        self._handler = _DebouncedHandler(on_changed)
        self._observer = Observer()

    def start(self) -> None:
        self._observer.schedule(self._handler, str(self.repo_root), recursive=True)
        self._observer.start()

    def stop(self) -> None:
        self._observer.stop()
        self._observer.join(timeout=5)

    def run_forever(self) -> None:
        self.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()
