"""Strict path resolution for the shared Raw capture database."""
from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path, PureWindowsPath
from typing import Any


CANONICAL_DB_RELATIVE_PATH = "runtime_data/market_capture/market_raw.sqlite3"
CANONICAL_OPERATIONAL_DATA_ROOT = Path(r"D:\chatgpr\AI-Kiwoom-Gateway")
_EXPECTED_ORIGIN_FRAGMENTS = (
    "github.com/cje2142/ai-kiwoom-gateway.git",
    "github.com:cje2142/ai-kiwoom-gateway.git",
)


def resolve_repo_relative_db_path(repo_root: str | Path, relative_path: str) -> Path:
    """Resolve the one permitted repository-relative Raw DB path without I/O."""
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


def _origin_url(git_config: str) -> str:
    section = re.search(
        r'(?ms)^\[remote "origin"\]\s*\n(.*?)(?=^\[|\Z)',
        git_config,
    )
    if section is None:
        raise ValueError("operational data root has no origin remote")
    url = re.search(r"(?m)^\s*url\s*=\s*(\S+)\s*$", section.group(1))
    if url is None:
        raise ValueError("operational data root origin URL is missing")
    return url.group(1).lower()


def resolve_operational_data_root(operational_data_root: str | Path) -> Path:
    """Validate the explicitly approved canonical Gateway checkout root.

    Candidate code may live in an isolated worktree, but the database root must
    remain the fixed canonical local workspace selected by project policy.
    """
    if not isinstance(operational_data_root, (str, Path)):
        raise ValueError("operational data root must be an explicit absolute path")
    raw = os.fspath(operational_data_root)
    if not raw.strip():
        raise ValueError("operational data root must not be empty")
    requested = Path(raw).expanduser()
    if not requested.is_absolute():
        raise ValueError("operational data root must be absolute")

    expected_text = os.path.normcase(os.path.normpath(
        os.fspath(CANONICAL_OPERATIONAL_DATA_ROOT)
    ))
    requested_text = os.path.normcase(os.path.normpath(os.fspath(requested)))
    if requested_text != expected_text:
        raise ValueError("operational data root does not match the canonical Gateway workspace")

    try:
        root = requested.resolve(strict=True)
    except OSError as exc:
        raise ValueError("canonical operational data root does not exist") from exc
    if not root.is_dir():
        raise ValueError("canonical operational data root must be a directory")
    if os.path.normcase(os.path.normpath(os.fspath(root))) != expected_text:
        raise ValueError("canonical operational data root resolves through an alias or junction")

    git_dir = root / ".git"
    if not git_dir.is_dir():
        raise ValueError("canonical operational data root must be a primary Git checkout")
    git_config_path = git_dir / "config"
    if not git_config_path.is_file():
        raise ValueError("canonical operational data root Git config is missing")
    origin = _origin_url(git_config_path.read_text(encoding="utf-8"))
    if not any(fragment in origin for fragment in _EXPECTED_ORIGIN_FRAGMENTS):
        raise ValueError("canonical operational data root origin is not AI-Kiwoom-Gateway")

    pyproject = root / "pyproject.toml"
    schema = root / "04_Core" / "storage" / "schema_v0.1.sql"
    instructions = root / "PROJECT_INSTRUCTIONS.md"
    if not pyproject.is_file() or not schema.is_file() or not instructions.is_file():
        raise ValueError("canonical Gateway repository markers are incomplete")
    metadata: dict[str, Any] = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    if metadata.get("project", {}).get("name") != "ai-kiwoom-gateway":
        raise ValueError("operational data root project identity mismatch")
    return root


def resolve_operational_db_path(
    relative_path: str,
    operational_data_root: str | Path,
) -> Path:
    """Resolve the approved Raw DB under the separately validated canonical root."""
    root = resolve_operational_data_root(operational_data_root)
    candidate = resolve_repo_relative_db_path(root, relative_path)
    resolved = candidate.resolve(strict=False)
    expected_text = os.path.normcase(os.path.normpath(os.fspath(candidate)))
    resolved_text = os.path.normcase(os.path.normpath(os.fspath(resolved)))
    if resolved_text != expected_text:
        raise ValueError("operational DB path resolves through a symlink or junction")
    return candidate
