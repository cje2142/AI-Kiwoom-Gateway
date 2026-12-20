"""Read only G5 Storage DB metadata; never select Raw payloads."""
from __future__ import annotations

import argparse
import json

import apsw


def read_metadata(database_path: str, source_identity: str, collector_id: str) -> dict[str, object]:
    """Return integrity/schema/coverage/cursor metadata through read-only APSW."""
    connection = apsw.Connection(database_path, flags=apsw.SQLITE_OPEN_READONLY)
    try:
        connection.execute("PRAGMA query_only=ON")
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        schema = connection.execute(
            "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
        ).fetchone()
        raw = connection.execute(
            "SELECT COUNT(*), MIN(collector_sequence), MAX(collector_sequence) "
            "FROM raw_capture WHERE collector_id=?",
            (collector_id,),
        ).fetchone()
        cursor = list(connection.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
            "WHERE source_identity=? AND collector_id=?",
            (source_identity, collector_id),
        ))
        return {
            "integrity": integrity,
            "schema": schema[0] if schema else None,
            "raw_count": int(raw[0]),
            "raw_min": raw[1],
            "raw_max": raw[2],
            "cursor_count": len(cursor),
            "cursor": int(cursor[0][0]) if cursor else None,
        }
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("database")
    parser.add_argument("source_identity")
    parser.add_argument("collector_id")
    args = parser.parse_args()
    print(json.dumps(
        read_metadata(args.database, args.source_identity, args.collector_id),
        separators=(",", ":"),
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
