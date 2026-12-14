from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

MAX_READ_BYTES = 1_048_576
MAX_WRITE_BYTES = 1_048_576
MAX_ENTRIES = 500


def list_directory(path: Path, limit: int = MAX_ENTRIES) -> list[dict]:
    """Return metadata only; never reads file contents."""
    entries: list[dict] = []
    for entry in sorted(path.iterdir(), key=lambda item: item.name.casefold()):
        if len(entries) >= limit:
            break
        try:
            stat = entry.stat()
            entries.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "type": "directory" if entry.is_dir() else "file",
                    "size_bytes": stat.st_size if entry.is_file() else None,
                }
            )
        except (OSError, PermissionError):
            continue
    return entries


def read_text_file(path: Path, max_bytes: int = MAX_READ_BYTES) -> dict:
    """Read a bounded text file as UTF-8, with replacement for invalid bytes."""
    if not path.is_file():
        raise FileNotFoundError(str(path))

    size = path.stat().st_size
    if size > max_bytes:
        raise ValueError(f"File exceeds the {max_bytes} byte read limit")

    data = path.read_bytes()
    return {
        "path": str(path),
        "size_bytes": size,
        "content": data.decode("utf-8", errors="replace"),
    }


def write_text_file(path: Path, content: str, max_bytes: int = MAX_WRITE_BYTES) -> dict:
    """Atomically create or replace one UTF-8 file in an existing directory."""
    if not isinstance(content, str):
        raise ValueError("File content must be text")
    data = content.encode("utf-8")
    if len(data) > max_bytes:
        raise ValueError(f"File exceeds the {max_bytes} byte write limit")
    if not path.parent.is_dir():
        raise FileNotFoundError("Parent directory does not exist")
    if path.exists() and path.is_dir():
        raise IsADirectoryError(str(path))

    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as handle:
            temporary_path = handle.name
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass

    return {
        "path": str(path),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "status": "created_or_updated",
    }
