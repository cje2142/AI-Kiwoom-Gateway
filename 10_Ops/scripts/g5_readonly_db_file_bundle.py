"""Emit a stable, read-only SHA-256 bundle for a SQLite DB and its sidecars."""
from __future__ import annotations

import json
from pathlib import Path
import sys

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_SOURCE_ROOT = _REPOSITORY_ROOT / "04_Core" / "src"
if str(_SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(_SOURCE_ROOT))

from ai_kiwoom_gateway.storage.database_file_snapshot import (  # noqa: E402
    capture_database_file_bundle,
)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: g5_readonly_db_file_bundle.py <absolute-database-path>", file=sys.stderr)
        return 2
    try:
        bundle = capture_database_file_bundle(sys.argv[1])
        print(json.dumps(bundle.to_manifest_hashes(), separators=(",", ":")))
        return 0
    except Exception as exc:
        print(
            f"DB_FILE_BUNDLE_REJECTED: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
