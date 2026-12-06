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

        # Match the schema's actual SQLite semantics: connection PRAGMAs are
        # applied in autocommit mode. Do not wrap the complete schema script
        # in an extra BEGIN; SQLiteStore.initialize_schema() currently relies
        # on sqlite3.executescript(), whose script behavior is not equivalent
        # to a caller-managed single transaction.
        for statement in statements:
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
                self.raw.execute(statement)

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


def test_apsw_script_failure_leaves_prior_schema_statement(tmp_path: Path) -> None:
    db = _apsw(tmp_path / "script-partial.db")
    try:
        with pytest.raises(apsw.SQLError):
            db.executescript(
                "CREATE TABLE script_partial(id INTEGER);\n"
                "INSERT INTO deliberately_missing(id) VALUES(1);\n"
            )
        # The current SQLiteStore uses sqlite3.executescript() without an
        # outer transaction, so completed statements remain after a later
        # statement fails. The APSW facade must not invent atomicity here.
        assert db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='script_partial'"
        ).fetchone()[0] == 1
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


class _SqliteCompatibleApswError(sqlite3.Error):
    """Test-boundary exception preserving the original APSW failure as cause."""


class _StoreBoundaryCursor(_ApswCursor):
    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> "_StoreBoundaryCursor":
        try:
            super().execute(sql, bindings)
        except apsw.Error as exc:
            raise _SqliteCompatibleApswError(str(exc)) from exc
        return self


class _StoreBoundaryApswConnection(_ApswConnection):
    """Test-only connection facade exposing SQLiteStore's sqlite3-facing API.

    It keeps exactly one APSW connection. It is deliberately a contract probe,
    not production adapter code and not an adapter approval.
    """

    def __init__(self, raw: apsw.Connection) -> None:
        super().__init__(raw)
        self.connection_id = id(raw)
        self.execute_connection_ids: list[int] = []
        self.commit_count = 0
        self.rollback_count = 0
        self.force_cas_rowcount_zero = False

    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> _StoreBoundaryCursor:
        self.ensure_open()
        self.execute_connection_ids.append(id(self.raw))
        cursor = _StoreBoundaryCursor(self).execute(sql, bindings)
        normalized = " ".join(sql.upper().split())
        if (
            self.force_cas_rowcount_zero
            and normalized.startswith("UPDATE SOURCE_CURSOR_CHECKPOINT")
        ):
            self.force_cas_rowcount_zero = False
            cursor.rowcount = 0
        return cursor

    def cursor(self) -> _StoreBoundaryCursor:
        self.ensure_open()
        self.execute_connection_ids.append(id(self.raw))
        return _StoreBoundaryCursor(self)

    def executescript(self, script: str) -> None:
        self.execute_connection_ids.append(id(self.raw))
        try:
            super().executescript(script)
        except apsw.Error as exc:
            raise _SqliteCompatibleApswError(str(exc)) from exc

    def commit(self) -> None:
        self.ensure_open()
        self.commit_count += 1
        if not self.raw.get_autocommit():
            try:
                self.raw.execute("COMMIT")
            except apsw.Error as exc:
                raise _SqliteCompatibleApswError(str(exc)) from exc

    def rollback(self) -> None:
        self.ensure_open()
        self.rollback_count += 1
        if not self.raw.get_autocommit():
            try:
                self.raw.execute("ROLLBACK")
            except apsw.Error as exc:
                raise _SqliteCompatibleApswError(str(exc)) from exc

    @staticmethod
    def binary(value: bytes) -> memoryview:
        # This is the exact object type returned by sqlite3.Binary().
        # APSW must accept its buffer protocol without opening another DB handle.
        return sqlite3.Binary(value)


def test_store_boundary_uses_one_apsw_connection_and_row_blob_contract(tmp_path: Path) -> None:
    raw = apsw.Connection(str(tmp_path / "store-boundary.sqlite3"))
    db = _StoreBoundaryApswConnection(raw)
    try:
        connection_identity = id(raw)
        db.execute(
            "CREATE TABLE boundary_sample(id INTEGER PRIMARY KEY, name TEXT, payload BLOB NOT NULL)"
        )
        payload = b"\x00\x01\xff"
        db.execute(
            "INSERT INTO boundary_sample(name,payload) VALUES (?,?)",
            ("synthetic", db.binary(payload)),
        )
        db.commit()

        row = db.execute(
            "SELECT id,name,payload FROM boundary_sample WHERE name=?",
            ("synthetic",),
        ).fetchone()
        assert row is not None
        assert row[0] == 1
        assert row["name"] == "synthetic"
        assert bytes(row["payload"]) == payload
        assert len(row) == 3
        assert row.keys() == ["id", "name", "payload"]

        db.execute("BEGIN IMMEDIATE")
        updated = db.execute(
            "UPDATE boundary_sample SET name=? WHERE id=?",
            ("should_rollback", row["id"]),
        )
        assert updated.rowcount == 1
        db.rollback()

        after = db.execute("SELECT name FROM boundary_sample WHERE id=1").fetchone()
        assert after is not None and after["name"] == "synthetic"
        assert db.connection_id == connection_identity
        assert set(db.execute_connection_ids) == {connection_identity}
        assert db.rollback_count == 1
        assert db.commit_count == 1
    finally:
        db.close()


def test_store_boundary_translates_apsw_error_as_sqlite_error_with_cause(
    tmp_path: Path,
) -> None:
    db = _StoreBoundaryApswConnection(
        apsw.Connection(str(tmp_path / "store-boundary-errors.sqlite3"))
    )
    try:
        db.execute("CREATE TABLE unique_sample(value TEXT UNIQUE)")
        db.execute("INSERT INTO unique_sample(value) VALUES (?)", ("same",))
        db.commit()

        with pytest.raises(_SqliteCompatibleApswError) as captured:
            db.execute("INSERT INTO unique_sample(value) VALUES (?)", ("same",))

        assert isinstance(captured.value, sqlite3.Error)
        assert isinstance(captured.value.__cause__, apsw.ConstraintError)
        assert "UNIQUE" in str(captured.value).upper()
        db.rollback()
    finally:
        db.close()


def test_store_boundary_rolls_back_transaction_after_apsw_constraint_error(
    tmp_path: Path,
) -> None:
    db = _StoreBoundaryApswConnection(
        apsw.Connection(str(tmp_path / "store-boundary-rollback.sqlite3"))
    )
    try:
        db.execute("CREATE TABLE checked_sample(value INTEGER CHECK(value > 0))")
        db.commit()
        db.execute("BEGIN IMMEDIATE")
        with pytest.raises(_SqliteCompatibleApswError):
            db.execute("INSERT INTO checked_sample(value) VALUES (?)", (-1,))
        assert db.raw.get_autocommit() is False
        db.rollback()
        assert db.execute("SELECT COUNT(*) FROM checked_sample").fetchone()[0] == 0
        assert db.raw.get_autocommit()
    finally:
        db.close()


def test_store_boundary_accepts_sqlite3_binary_and_translates_script_errors(
    tmp_path: Path,
) -> None:
    db = _StoreBoundaryApswConnection(
        apsw.Connection(str(tmp_path / "store-boundary-script.sqlite3"))
    )
    try:
        # Match the actual SQLiteStore argument construction exactly.
        payload = b"\x00\x01\xffStoreBinary"
        sqlite_binary = sqlite3.Binary(payload)
        assert isinstance(sqlite_binary, memoryview)

        db.execute(
            "CREATE TABLE binary_sample(payload BLOB NOT NULL)"
        )
        db.execute(
            "INSERT INTO binary_sample(payload) VALUES (?)",
            (sqlite_binary,),
        )
        db.commit()
        stored = db.execute("SELECT payload FROM binary_sample").fetchone()
        assert stored is not None and bytes(stored[0]) == payload

        with pytest.raises(_SqliteCompatibleApswError) as captured:
            db.executescript(
                "CREATE TABLE script_partial_boundary(id INTEGER);\n"
                "INSERT INTO missing_script_table(id) VALUES (1);\n"
            )
        assert isinstance(captured.value, sqlite3.Error)
        assert isinstance(captured.value.__cause__, apsw.Error)
        # This mirrors stdlib executescript's completed-statement behavior.
        assert db.execute(
            "SELECT COUNT(*) FROM sqlite_master "
            "WHERE type='table' AND name='script_partial_boundary'"
        ).fetchone()[0] == 1
    finally:
        db.close()



def test_actual_sqlite_store_and_allocator_methods_accept_apsw_boundary(
    tmp_path: Path,
) -> None:
    from ai_kiwoom_gateway.capture.models import PendingRawCapture
    from ai_kiwoom_gateway.errors import StorageError
    from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
    from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

    raw = apsw.Connection(str(tmp_path / "actual-store-boundary.sqlite3"))
    db = _StoreBoundaryApswConnection(raw)
    store = SQLiteStore(db)
    try:
        store.initialize_schema(SCHEMA_V02, expected_version="0.2")
        store.create_session(
            session_id="adapter-session",
            gateway_version="test",
            gateway_commit="synthetic",
            config_hash="synthetic",
            host_instance_id="test-host",
        )

        # The real Store catches sqlite3.Error. The adapter boundary must
        # translate APSW's native constraint error into that hierarchy.
        with pytest.raises(StorageError) as duplicate:
            store.create_session(
                session_id="adapter-session",
                gateway_version="test",
                gateway_commit="synthetic",
                config_hash="synthetic",
                host_instance_id="test-host",
            )
        translated = duplicate.value.__cause__
        assert isinstance(translated, _SqliteCompatibleApswError)
        assert isinstance(translated.__cause__, apsw.ConstraintError)

        payload = b"\x00\x01\xffactual-store-binary"
        now = __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        )
        capture = PendingRawCapture(
            capture_id="adapter-raw-1",
            session_id="adapter-session",
            collector_id="adapter-collector",
            collector_sequence=1,
            source="SYNTHETIC",
            source_channel="KIWOOM_OPENAPI_PLUS",
            source_endpoint="synthetic://store-boundary",
            transport="SYNTHETIC",
            capture_type="RAW_REALTIME_EVENT",
            asset_class="EQUITY",
            market="KOSPI",
            symbol="005930",
            request_id=None,
            subscription_id="adapter-subscription",
            source_time_raw=None,
            source_time=None,
            source_time_quality="UNAVAILABLE",
            received_at=now,
            capture_completed_at=now,
            capture_fidelity="STRUCTURED_NATIVE",
            request_context={"adapter_test": True},
            payload_encoding="JSON",
            payload_raw=payload,
            payload_sha256=hashlib.sha256(payload).hexdigest(),
            payload_size_bytes=len(payload),
            transport_status="SYNTHETIC_OK",
            validation={"synthetic": True},
            metadata={"test_only": True},
        )
        # SQLiteStore itself calls sqlite3.Binary(payload_raw). The facade
        # passes that memoryview straight to APSW; no custom bytes conversion.
        store.insert_raw_capture(capture, store_sequence=1)
        fetched = store.fetch_raw_capture("adapter-raw-1")
        assert fetched is not None
        assert fetched["capture_id"] == "adapter-raw-1"
        assert bytes(fetched["payload_raw"]) == payload
        assert fetched[0] == "adapter-raw-1"

        # Exercise the production source-cursor transaction through this same
        # APSW-backed connection facade, including both CAS failure paths.
        store.initialize_source_cursor_checkpoint(
            source_identity="adapter-provider",
            collector_id="adapter-collector",
            initial_sequence=0,
        )
        from dataclasses import replace

        store.persist_raw_capture_with_source_cursor(
            replace(capture, capture_id="adapter-cursor-success"),
            store_sequence=2,
            source_identity="adapter-provider",
            expected_previous_sequence=0,
            adapter_sequence=1,
        )
        assert store.load_source_cursor_checkpoint(
            source_identity="adapter-provider",
            collector_id="adapter-collector",
        ) == 1
        assert store.fetch_raw_capture("adapter-cursor-success") is not None

        with pytest.raises(StorageError):
            store.persist_raw_capture_with_source_cursor(
                replace(capture, capture_id="adapter-cursor-stale"),
                store_sequence=3,
                source_identity="adapter-provider",
                expected_previous_sequence=0,
                adapter_sequence=1,
            )
        assert store.fetch_raw_capture("adapter-cursor-stale") is None
        assert store.load_source_cursor_checkpoint(
            source_identity="adapter-provider",
            collector_id="adapter-collector",
        ) == 1

        db.force_cas_rowcount_zero = True
        with pytest.raises(StorageError):
            store.persist_raw_capture_with_source_cursor(
                replace(
                    capture,
                    capture_id="adapter-cursor-rollback",
                    collector_sequence=2,
                ),
                store_sequence=4,
                source_identity="adapter-provider",
                expected_previous_sequence=1,
                adapter_sequence=2,
            )
        assert db.force_cas_rowcount_zero is False
        assert store.fetch_raw_capture("adapter-cursor-rollback") is None
        assert store.load_source_cursor_checkpoint(
            source_identity="adapter-provider",
            collector_id="adapter-collector",
        ) == 1
        assert raw.get_autocommit()

        allocator = StoreSequenceAllocator(db, range_size=2)
        assert store.connection is db
        assert allocator._connection is db
        assert store.connection is allocator._connection
        assert asyncio.run(allocator.next_sequence()) == 1
        assert asyncio.run(allocator.next_sequence()) == 2
        assert db.execute(
            "SELECT next_value FROM sequence_allocator WHERE name=?",
            ("store_sequence",),
        ).fetchone()[0] == 3

        assert db.connection_id == id(raw)
        assert set(db.execute_connection_ids) == {id(raw)}
        assert raw.get_autocommit()
        print("ACTUAL_SQLITESTORE_APSW_BOUNDARY=PASS")
        print("SQLITE_ERROR_TRANSLATION_USED_BY_STORE=PASS")
        print("SQLITE3_BINARY_MEMORYVIEW_TO_APSW_BLOB=PASS")
        print("STORE_ROW_ACCESS=PASS")
        print("ALLOCATOR_SAME_CONNECTION=PASS")
        print("SINGLE_APSW_CONNECTION_IDENTITY=PASS")
        print("APSW_SOURCE_CURSOR_SUCCESS=PASS")
        print("APSW_SOURCE_CURSOR_CAS_CONFLICT=PASS")
        print("APSW_SOURCE_CURSOR_POST_INSERT_ROLLBACK=PASS")
    finally:
        store.close()
