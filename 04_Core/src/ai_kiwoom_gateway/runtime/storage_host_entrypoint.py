"""Dry-run-only Storage Host entrypoint.

This C4-2 entrypoint performs configuration preflight only. It never creates
StorageIngestionRuntime/Host, SQLite connections, collectors, schedulers,
credentials, or network activity.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from ai_kiwoom_gateway.runtime.storage_host_preflight import (
    load_storage_host_config,
    preflight_storage_host,
)

EXIT_OK = 0
EXIT_BLOCKED = 2
EXIT_USAGE = 3


def _emit(payload: dict[str, object]) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="storage-host-dryrun",
        description="Read-only Storage Host preflight; C4-2 has no activation path.",
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--runtime-root", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if not args.dry_run:
        _emit({
            "verdict": "BLOCKED",
            "reason_codes": ["DRY_RUN_FLAG_REQUIRED"],
            "enabled": False,
            "activation_authorized": False,
            "dry_run": False,
            "runtime_constructed": False,
            "database_opened": False,
            "network_start_performed": False,
        })
        return EXIT_USAGE

    try:
        config = load_storage_host_config(Path(args.config))
        result = preflight_storage_host(config, runtime_root=Path(args.runtime_root))
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        _emit({
            "verdict": "BLOCKED",
            "reason_codes": ["STORAGE_PREFLIGHT_INPUT_INVALID"],
            "error_type": type(exc).__name__,
            "enabled": False,
            "activation_authorized": False,
            "dry_run": True,
            "runtime_constructed": False,
            "database_opened": False,
            "network_start_performed": False,
        })
        return EXIT_BLOCKED

    _emit({
        "verdict": result.verdict,
        "reason_codes": list(result.reason_codes),
        "enabled": result.enabled,
        "activation_authorized": result.activation_authorized,
        "dry_run": True,
        "runtime_constructed": False,
        "database_opened": result.database_opened,
        "network_start_performed": result.network_start_performed,
    })
    return EXIT_OK if result.verdict == "PREFLIGHT_READY_DISABLED" else EXIT_BLOCKED


if __name__ == "__main__":
    raise SystemExit(main())
