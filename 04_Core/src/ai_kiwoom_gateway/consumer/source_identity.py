"""Read-only source identity snapshot for the Consumer startup path.

This module reports import origins and on-disk fingerprints. It does not claim
that disk bytes are identical to code objects already resident in memory.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


MODULES = (
    "ai_kiwoom_gateway.consumer.openapi_stock_bridge",
    "ai_kiwoom_gateway.consumer.runtime",
    "ai_kiwoom_gateway.consumer.app",
    "ai_kiwoom_gateway.quality.realtime_common",
)
RUNNER = "09_Validation/tools/run_consumer_api.py"


def _git_value(root: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        )
        return completed.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _relative_or_external(path: str | None, root: Path) -> str | None:
    if not path:
        return None
    try:
        resolved = Path(path).resolve()
        return resolved.relative_to(root).as_posix()
    except (OSError, ValueError):
        return "EXTERNAL_OR_UNRESOLVED"


def _disk_fingerprint(path: str | None, root: Path) -> dict[str, Any]:
    if not path:
        return {"status": "NO_FILE_ORIGIN"}
    try:
        file_path = Path(path).resolve(strict=True)
        if not file_path.is_file():
            return {"status": "NOT_A_REGULAR_FILE"}
        data = file_path.read_bytes()
        return {
            "status": "PRESENT",
            "relative_path": _relative_or_external(str(file_path), root),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha1": hashlib.sha1(
                b"blob " + str(len(data)).encode("ascii") + b"\0" + data
            ).hexdigest(),
        }
    except OSError as exc:
        return {"status": "READ_ERROR", "error_type": type(exc).__name__}


def _module_report(name: str, root: Path) -> dict[str, Any]:
    try:
        module = sys.modules.get(name)
        if module is None:
            module = importlib.import_module(name)
        spec = getattr(module, "__spec__", None)
        file_path = getattr(module, "__file__", None)
        origin = getattr(spec, "origin", None) if spec is not None else None
        report = {
            "module": name,
            "module_file": _disk_fingerprint(file_path, root),
            "spec_origin": _relative_or_external(origin, root),
            "loader_type": (
                type(getattr(spec, "loader", None)).__name__
                if spec is not None
                else None
            ),
            "loaded_in_sys_modules": name in sys.modules,
        }
        return report
    except Exception as exc:
        return {
            "module": name,
            "status": "IMPORT_OR_INSPECTION_ERROR",
            "error_type": type(exc).__name__,
        }


def build_source_identity(root: str | Path | None = None) -> dict[str, Any]:
    """Build one bounded, read-only report for the current Python process."""
    default_root = Path(__file__).resolve().parents[4]
    repo = Path(root or default_root).resolve()
    python_path = Path(sys.executable).resolve()
    try:
        python_bytes = python_path.read_bytes()
        python_sha256 = hashlib.sha256(python_bytes).hexdigest()
    except OSError:
        python_sha256 = None

    sys_path_rows = []
    for index, entry in enumerate(sys.path):
        normalized = entry or os.getcwd()
        sys_path_rows.append({
            "index": index,
            "path": _relative_or_external(normalized, repo),
        })

    # Import each explicitly declared Consumer module in this process before
    # taking its identity snapshot; this mirrors the modules used by the Runner.
    modules = [_module_report(name, repo) for name in MODULES]
    git_head = _git_value(repo, "rev-parse", "HEAD")
    git_branch = _git_value(repo, "branch", "--show-current")
    runner_path = (repo / RUNNER).resolve()

    return {
        "schema_version": "consumer-source-identity-0.1",
        "status": "READ_ONLY_DIAGNOSTIC",
        "claim_scope": "IMPORT_ORIGIN_AND_CURRENT_DISK_FINGERPRINTS",
        "memory_byte_identity": "NOT_PROVEN",
        "process": {
            "pid": os.getpid(),
            "python_version": sys.version.split()[0],
            "executable_relative_path": _relative_or_external(
                str(python_path), repo
            ),
            "executable_sha256": python_sha256,
            "prefix_kind": (
                "VIRTUAL_ENV"
                if os.environ.get("VIRTUAL_ENV")
                else "PYTHON_INSTALL"
            ),
        },
        "repository": {
            "head": git_head,
            "branch": git_branch,
            "worktree_dirty": bool(_git_value(repo, "status", "--porcelain")),
        },
        "runner": {
            "relative_path": _relative_or_external(str(runner_path), repo),
            **_disk_fingerprint(str(runner_path), repo),
        },
        "sys_path": sys_path_rows,
        "modules": modules,
        "secrets_or_environment_values_emitted": False,
        "command_line_emitted": False,
        "database_paths_emitted": False,
    }


def format_source_identity(report: dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
