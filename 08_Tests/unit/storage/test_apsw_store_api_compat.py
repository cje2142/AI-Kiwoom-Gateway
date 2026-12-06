"""Synthetic Store API contract compatibility checks for APSW.

No production Store, Writer, Runtime or Consumer code is modified. The current
SQLiteStore cannot consume APSW directly because its error handling, Binary
binding and Row expectations are stdlib-specific. These checks compare the
specific Store-facing operations across disposable databases only.
"""
from __future__ import annotations

import asyncio
import hashlib
import sqlite3
from pathlib import Path
from typing import Any

import apsw
import pytest

from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator

SCHEMA_V01 = Path("04_Core/storage/schema_v0.1.sql")
SCHEMA_V02 = Path("04_Core/storage/schema_v0.2.sql")


class _Row:
    def __init__(self, names: tuple[str, ...], values: tuple[Any, ...]) -> None:
        self._names = names
        self._values = tuple(values)
        self._indices = {name: i for i, name in enumerate(names)}

    def __getitem__(self, key: int | str) -> Any:
        return self._values[self._indices[key] if isinstance(key, str) else key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def keys(self) -> list[str]:
        return list(self._names)


class _ApswCursor:
    def __init__(self, connection: "_ApswConnection") -> None:
        self._connection = connection
        self._raw: apsw.Cursor | None = None
        self._columns: tuple[str, ...] = ()
        self.rowcount = -1

    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> "_ApswCursor":
        self._connection.ensure_open()
        self._raw = self._connection.raw.cursor()
        self._raw.execute(sql, bindings)
        try:
            description = self._raw.getdescription()
        except apsw.ExecutionCompleteError:
            description = None
        self._columns = tuple(item[0] for item in description) if description else ()
        self.rowcount = int(self._connection.raw.changes())
        return self

    def fetchone(self) -> _Row | None:
        if self._raw is None:
            raise RuntimeError("execute() required")
        if not self._columns:
            return None
        row = self._raw.fetchone()
        return None if row is None else _Row(self._columns, row)

    def fetchall(self) -> list[_Row]:
        if self._raw is None:
            raise RuntimeError("execute() required")
        if not self._columns:
            return []
        return [_Row(self._columns, row) for row in self._raw.fetchall()]


class _ApswConnection:
    """Test-only adapter facade; not suitable for runtime use."""

    def __init__(self, raw: apsw.Connection) -> None:
        self.raw = raw
        self._closed = False

    def ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("connection is closed")

    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> _ApswCursor:
        self.ensure_open()
        return _ApswCursor(self).execute(sql, bindings)

    def cursor(self) -> _ApswCursor:
        self.ensure_open()
        return _ApswCursor(self)

    def commit(self) -> None:
        self.ensure_open()
        if not self.raw.get_autocommit():
            self.raw.execute("COMMIT")

    def rollback(self) -> None:
        self.ensure_open()
        if not self.raw.get_autocommit():
            self.raw.execute("ROLLBACK")

    def executescript(self, script: str) -> None:
        self.ensure_open()
        pending = ""
        statements: list[str] = []
        for line in script.splitlines():
            pending += line + "\n"
            if sqlite3.complete_statement(pending):
                statement = pending.strip()
                if statement:
                    statements.append(statement)
                pending = ""
        if pending.strip():
            raise ValueError("incomplete SQL script")

        # SQLite rejects journal_mode changes inside a transaction. The
        # schema's connection PRAGMAs must therefore execute before BEGIN.
        transactional: list[str] = []
        for statement in statements:
            # The first schema statement may contain a leading SQL comment,
            # so normalize the executable SQL rather than the raw statement.
            executable = "\n".join(
                line for line in statement.splitlines()
                if line.strip() and not line.lstrip().startswith("--")
            )
            normalized = " ".join(executable.upper().rstrip(";").split())
            if normalized in {
                "PRAGMA JOURNAL_MODE=WAL",
                "PRAGMA FOREIGN_KEYS=ON",
            }:
                self.raw.execute(executable)
            else:
                transactional.append(statement)

        self.raw.execute("BEGIN")
        try:
            for statement in transactional:
                self.raw.execute(statement)
            self.raw.execute("COMMIT")
        except Exception:
            if not self.raw.get_autocommit():
                self.raw.execute("ROLLBACK")
            raise

    def close(self) -> None:
        if not self._closed:
            self.raw.close()
            self._closed = True


def _stdlib(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    return db


def _apsw(path: Path) -> _ApswConnection:
    return _ApswConnection(apsw.Connection(str(path)))


def _snapshot(db: Any) -> dict[str, Any]:
    tables = db.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    indexes = db.execute(
        "SELECT name,sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL ORDER BY name"
    ).fetchall()
    version = db.execute(
        "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
    ).fetchone()
    has_cursor = db.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='source_cursor_checkpoint'"
    ).fetchone()[0]
    return {
        "tables": tuple((r[0], r[1]) for r in tables),
        "indexes": tuple((r[0], r[1]) for r in indexes),
        "version": str(version[0]),
        "has_cursor": bool(has_cursor),
        "foreign_keys": int(db.execute("PRAGMA foreign_keys").fetchone()[0]),
        "journal_mode": str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(),
    }


@pytest.mark.parametrize(
    ("schema_path", "version", "has_cursor"),
    [(SCHEMA_V01, "0.1", False), (SCHEMA_V02, "0.2", True)],
)
def test_fresh_store_schema_parity(
    tmp_path: Path, schema_path: Path, version: str, has_cursor: bool
) -> None:
    script = schema_path.read_text(encoding="utf-8")
    std = _stdlib(tmp_path / f"stdlib-{version}.db")
    apsw_db = _apsw(tmp_path / f"apsw-{version}.db")
    try:
        std.executescript(script)
        std.commit()
        apsw_db.executescript(script)
        apsw_db.commit()
        std_snapshot = _snapshot(std)
        apsw_snapshot = _snapshot(apsw_db)
        assert apsw_snapshot == std_snapshot
        assert std_snapshot["version"] == version
        assert std_snapshot["has_cursor"] is has_cursor
        assert std_snapshot["foreign_keys"] == 1
        assert std_snapshot["journal_mode"] == "wal"
        assert std.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert apsw_db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        std.close()
        apsw_db.close()


def test_apsw_script_failure_rolls_back_partial_schema(tmp_path: Path) -> None:
    db = _apsw(tmp_path / "script-rollback.db")
    try:
        with pytest.raises(apsw.SQLError):
            db.executescript(
                "CREATE TABLE should_rollback(id INTEGER);\n"
                "INSERT INTO deliberately_missing(id) VALUES(1);\n"
            )
        assert db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='should_rollback'"
        ).fetchone()[0] == 0
    finally:
        db.close()


def test_stdlib_executescript_is_not_assumed_atomic(tmp_path: Path) -> None:
    db = _stdlib(tmp_path / "stdlib-script-observation.db")
    try:
        with pytest.raises(sqlite3.Error):
            db.executescript(
                "CREATE TABLE script_partial(id INTEGER);\n"
                "INSERT INTO deliberately_missing(id) VALUES(1);\n"
            )
        # CPython sqlite3.executescript leaves the completed DDL statement.
        assert db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='script_partial'"
        ).fetchone()[0] == 1
    finally:
        db.close()


def test_stdlib_and_apsw_explicit_policy_parity(tmp_path: Path) -> None:
    std = _stdlib(tmp_path / "policy-stdlib.db")
    apsw_db = _apsw(tmp_path / "policy-apsw.db")
    try:
        for db in (std, apsw_db):
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA busy_timeout=1250")
        def read_policy(db: Any) -> tuple[int, int, int, str]:
            return (
                int(db.execute("PRAGMA busy_timeout").fetchone()[0]),
                int(db.execute("PRAGMA foreign_keys").fetchone()[0]),
                int(db.execute("PRAGMA synchronous").fetchone()[0]),
                str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(),
            )
        assert read_policy(std) == read_policy(apsw_db)
        assert read_policy(std) == (1250, 1, 2, "delete")
    finally:
        std.close()
        apsw_db.close()


def test_blob_and_row_lookup_parity(tmp_path: Path) -> None:
    payload = b"\x00\x01\xffSQLiteStore\x00payload"
    digest = hashlib.sha256(payload).hexdigest()
    std = _stdlib(tmp_path / "blob-stdlib.db")
    apsw_db = _apsw(tmp_path / "blob-apsw.db")
    try:
        for db in (std, apsw_db):
            db.execute(
                "CREATE TABLE raw_capture(capture_id TEXT PRIMARY KEY,payload_raw BLOB NOT NULL,payload_sha256 TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO raw_capture VALUES(?,?,?)",
                ("capture-1", sqlite3.Binary(payload) if isinstance(db, sqlite3.Connection) else bytes(payload), digest),
            )
            db.commit()
        a = std.execute("SELECT capture_id,payload_raw,payload_sha256 FROM raw_capture").fetchone()
        b = apsw_db.execute("SELECT capture_id,payload_raw,payload_sha256 FROM raw_capture").fetchone()
        assert tuple(a) == tuple(b)
        assert a[0] == b[0] == a["capture_id"] == b["capture_id"]
        assert bytes(a["payload_raw"]) == bytes(b["payload_raw"]) == payload
        assert a["payload_sha256"] == b["payload_sha256"] == digest
        assert hashlib.sha256(bytes(b["payload_raw"])).hexdigest() == digest
    finally:
        std.close()
        apsw_db.close()


def test_allocator_and_store_share_one_injected_connection(tmp_path: Path) -> None:
    from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

    connection = sqlite3.connect(tmp_path / "identity.db")
    connection.execute(
        "CREATE TABLE sequence_allocator(name TEXT PRIMARY KEY,next_value INTEGER NOT NULL)"
    )
    connection.commit()
    store = SQLiteStore(connection)
    allocator = StoreSequenceAllocator(connection, range_size=2)
    assert store.connection is connection
    assert allocator._connection is connection
    assert store.connection is allocator._connection
    connection.close()


def test_allocator_reserves_using_only_injected_connection(tmp_path: Path) -> None:
    connection = sqlite3.connect(tmp_path / "allocator.db")
    connection.execute(
        "CREATE TABLE sequence_allocator(name TEXT PRIMARY KEY,next_value INTEGER NOT NULL)"
    )
    connection.commit()
    try:
        allocator = StoreSequenceAllocator(connection, range_size=2)
        assert asyncio.run(allocator.next_sequence()) == 1
        assert asyncio.run(allocator.next_sequence()) == 2
        assert connection.execute(
            "SELECT next_value FROM sequence_allocator WHERE name='store_sequence'"
        ).fetchone()[0] == 3
    finally:
        connection.close()
