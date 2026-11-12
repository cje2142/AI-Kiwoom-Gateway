"""Strict path resolution for the shared Raw capture database.

The resolver is lexical except for checking that an explicitly supplied
operational root is an existing Gateway checkout. It never opens the DB.
"""
from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath


CANONICAL_DB_RELATIVE_PATH = "runtime_data/market_capture/market_raw.sqlite3"
APPROVED_OPERATIONAL_GATEWAY_ROOT = Path(r"D:\\chatgpr\\AI-Kiwoom-Gateway")
_GATEWAY_ROOT_MARKERS = (
    Path("10_Ops") / "config" / "ops_config_v0.1.json",
    Path("03_Config") / "gateway_config.example.json",
)


def resolve_repo_relative_db_path(repo_root: str | Path, relative_path: str) -> Path:
    """Resolve the one approved repository-relative DB path without I/O."""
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


def resolve_operational_db_path(
    operational_root: str | Path,
    relative_path: str,
) -> Path:
    """Resolve the canonical DB beneath an explicitly supplied Gateway root.

    The operational root is not inferred from the Consumer script location.
    It must be absolute, exist, contain Git metadata, and contain the expected
    Gateway configuration markers. These structural checks do not grant
    runtime authorization; the caller must supply the separately approved root.
    """
    if not isinstance(operational_root, (str, Path)) or not str(operational_root).strip():
        raise ValueError("operational database root must be explicitly supplied")

    root = Path(operational_root)
    if not root.is_absolute():
        raise ValueError("operational database root must be absolute")
    try:
        root = root.resolve(strict=True)
        approved_root = Path(APPROVED_OPERATIONAL_GATEWAY_ROOT).resolve(strict=True)
    except OSError as exc:
        raise ValueError("operational database root must exist") from exc
    if os.path.normcase(os.path.normpath(str(root))) != os.path.normcase(
        os.path.normpath(str(approved_root))
    ):
        raise ValueError("operational database root must match the approved canonical Gateway checkout")
    if not root.is_dir():
        raise ValueError("operational database root must be an existing directory")
    if not (root / ".git").exists():
        raise ValueError("operational database root must be a Gateway Git checkout")
    missing_markers = [
        str(marker).replace("\\", "/")
        for marker in _GATEWAY_ROOT_MARKERS
        if not (root / marker).is_file()
    ]
    if missing_markers:
        raise ValueError(
            "operational database root is missing Gateway markers: "
            + ", ".join(missing_markers)
        )

    return resolve_repo_relative_db_path(root, relative_path)
