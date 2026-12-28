from __future__ import annotations

import os
import stat
from pathlib import Path

MAX_READ_BYTES = 1_048_576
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

    if max_bytes < 1:
        raise ValueError("File read limit must be positive")

    # Check the opened file rather than trusting a path stat followed by
    # an unbounded read. A file can grow while another process is writing it.
    with path.open("rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise OSError("Only regular files can be read")
        if info.st_size > max_bytes:
            raise ValueError(f"File exceeds the {max_bytes} byte read limit")
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"File exceeds the {max_bytes} byte read limit")

    return {
        "path": str(path),
        "size_bytes": len(data),
        "content": data.decode("utf-8", errors="replace"),
    }
