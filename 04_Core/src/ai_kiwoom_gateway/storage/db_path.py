"""Pure lexical path resolution for the shared Raw capture database.

This module deliberately does not inspect or open the target path.
"""
from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath


CANONICAL_DB_RELATIVE_PATH = "runtime_data/market_capture/market_raw.sqlite3"


def resolve_repo_relative_db_path(repo_root: str | Path, relative_path: str) -> Path:
    """Resolve the canonical repository-relative DB path without filesystem I/O."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("database path must be a non-empty repository-relative path")

    normalized = relative_path.replace("\\", "/")
    if normalized != CANONICAL_DB_RELATIVE_PATH:
        raise ValueError("database path must match the approved canonical relative path")
    windows_path = PureWindowsPath(normalized)
    if windows_path.is_absolute() or windows_path.drive:
        raise ValueError("database path must not be rooted")
    parts = normalized.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("database path must be canonical and must not traverse")

    root_text = os.path.normpath(os.fspath(repo_root))
    if not os.path.isabs(root_text):
        raise ValueError("repository root must be absolute")
    candidate = os.path.normpath(os.path.join(root_text, *parts))
    try:
        common = os.path.commonpath((root_text, candidate))
    except ValueError as exc:
        raise ValueError("database path is outside repository root") from exc
    if os.path.normcase(common) != os.path.normcase(root_text):
        raise ValueError("database path is outside repository root")
    return Path(candidate)
