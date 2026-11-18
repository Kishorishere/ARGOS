"""Atomic, locked JSON state files (settings, positions, alert state).

Writes go to a temp file in the same directory and are swapped in with
`os.replace`, under a stdlib lock file (`_FileLock`), so a crash or a concurrent writer
(API request + scheduled `run_brief.py`) can never leave a half-written file.
Every file carries `schema_version`; a newer version than the code knows is
refused instead of silently mis-read.
"""
from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import threading
import time

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
LOCK_TIMEOUT_S = 10
STALE_LOCK_S = 60


class SchemaVersionError(RuntimeError):
    pass


class _FileLock:
    """Minimal cross-process lock (stdlib only): exclusive-create a
    `<file>.lock`; a lock older than STALE_LOCK_S is treated as abandoned
    (crashed writer). Re-entrant within a thread."""

    _held = threading.local()

    def __init__(self, path: str, timeout: float = LOCK_TIMEOUT_S):
        self.path = path
        self.timeout = timeout

    def __enter__(self):
        depth = getattr(self._held, self.path, 0)
        if depth:
            setattr(self._held, self.path, depth + 1)
            return self
        deadline = time.time() + self.timeout
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                break
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) > STALE_LOCK_S:
                        os.unlink(self.path)
                        continue
                except OSError:
                    continue
                if time.time() > deadline:
                    raise TimeoutError(f"could not lock {self.path}")
                time.sleep(0.05)
        setattr(self._held, self.path, 1)
        return self

    def __exit__(self, *exc):
        depth = getattr(self._held, self.path, 1) - 1
        setattr(self._held, self.path, depth)
        if depth == 0:
            try:
                os.unlink(self.path)
            except OSError:
                pass
        return False


def _lock(path: Path) -> _FileLock:
    path.parent.mkdir(parents=True, exist_ok=True)
    return _FileLock(str(path) + ".lock")


def read_json(path: Path, default: Any = None, schema_version: int | None = None) -> Any:
    path = Path(path)
    if not path.exists():
        return default
    with _lock(path):
        data = json.loads(path.read_text(encoding="utf-8"))
    if schema_version is not None and isinstance(data, dict):
        v = int(data.get("schema_version") or 1)
        if v > schema_version:
            raise SchemaVersionError(
                f"{path.name} has schema_version {v}; this code understands ≤ {schema_version}")
    return data


def _atomic_write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_json(path: Path, data: Any) -> None:
    path = Path(path)
    with _lock(path):
        _atomic_write(path, data)


@contextmanager
def update_json(path: Path, default_factory: Callable[[], Any]) -> Iterator[Any]:
    """Read-modify-write under ONE lock: `with update_json(p, dict) as d: d[...] = ...`."""
    path = Path(path)
    with _lock(path):
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else default_factory()
        yield data
        _atomic_write(path, data)


__all__ = ["DATA_DIR", "SchemaVersionError", "read_json", "write_json", "update_json"]
