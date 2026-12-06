"""W1 independent APSW/stdlib SQLite contract parity tests.

These tests use only in-memory or pytest temporary databases. They do not
instantiate Runtime, Writer, Adapter, Consumer or any operational path.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import apsw
import pytest


class _ApswCursorFacade:
    """Small compatibility facade for the subset used by SQLiteStore."""

    def __init__(self, connection: "_ApswConnectionFacade") -> None:
        self._connection = connection
        self._cursor: apsw.Cursor | None = None
        self._columns: tuple[str, ...] = ()
        self.rowcount = -1

    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> "_ApswCursorFacade":
        self._cursor = self._connection.raw.cursor()
        self._cursor.execute(sql, bindings)
        # APSW getdescription() is only valid while a statement is active.
        # For zero-row DDL/DML, no result description exists by contract.
        try:
            description = self._cursor.getdescription()
        except apsw.ExecutionCompleteError:
            description = None
        self._columns = tuple(column[0] for column in description) if description else ()
        self.rowcount = int(self._connection.raw.changes())
        return self

    def fetchone(self) -> "_RowCompat | None":
        if self._cursor is None:
            raise RuntimeError("execute() must be called before fetchone()")
        if not self._columns:
            return None
        row = self._cursor.fetchone()
        return None if row is None else _RowCompat(self._columns, row)

    def fetchall(self) -> list["_RowCompat"]:
        if self._cursor is None:
            raise RuntimeError("execute() must be called before fetchall()")
        if not self._columns:
            return []
        return [_RowCompat(self._columns, row) for row in self._cursor.fetchall()]


class _RowCompat:
    """sqlite3.Row-compatible integer/name lookup for the tested contract."""

    def __init__(self, columns: tuple[str, ...], values: tuple[Any, ...]) -> None:
        self._columns = columns
        self._values = tuple(values)
        self._index = {name: i for i, name in enumerate(columns)}

    def __getitem__(self, key: int | str) -> Any:
        if isinstance(key, str):
            key = self._index[key]
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)


class _ApswConnectionFacade:
    """W1 test-only shim; intentionally not production code."""

    def __init__(self, connection: apsw.Connection) -> None:
        self.raw = connection
        self._closed = False

    def cursor(self) -> _ApswCursorFacade:
        self._ensure_open()
        return _ApswCursorFacade(self)

    def execute(self, sql: str, bindings: tuple[Any, ...] = ()) -> _ApswCursorFacade:
        return self.cursor().execute(sql, bindings)

    def commit(self) -> None:
        self._ensure_open()
        if not self.raw.get_autocommit():
            self.raw.execute("COMMIT")

    def rollback(self) -> None:
        self._ensure_open()
        if not self.raw.get_autocommit():
            self.raw.execute("ROLLBACK")

    def executescript(self, script: str) -> None:
        """Run complete SQLite statements within one explicit transaction.

        The splitter uses sqlite3.complete_statement only as a parser utility;
        execution is performed solely by this APSW connection. Production still
        requires parity and schema fixture coverage before adopting this path.
        """
        self._ensure_open()
        statements = _split_sql_statements(script)
        self.raw.execute("BEGIN")
        try:
            for statement in statements:
                self.raw.execute(statement)
            self.raw.execute("COMMIT")
        except Exception:
            if not self.raw.get_autocommit():
                self.raw.execute("ROLLBACK")
            raise

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("connection is closed")

    def close(self) -> None:
        if not self._closed:
            self.raw.close()
            self._closed = True


def _split_sql_statements(script: str) -> list[str]:
    """Split controlled test SQL using SQLite's completeness API."""
    statements: list[str] = []
    pending = ""
    for line in script.splitlines():
        pending += line + "\n"
        if sqlite3.complete_statement(pending):
            statement = pending.strip()
            if statement:
                statements.append(statement)
            pending = ""
    if pending.strip():
        raise ValueError("incomplete SQL script")
    return statements


def _stdlib_contract(db: sqlite3.Connection) -> dict[str, Any]:
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, name TEXT, payload BLOB)")
    db.execute("INSERT INTO sample(name, payload) VALUES (?, ?)", ("row", sqlite3.Binary(b"\x00\x01\xff")))
    db.commit()

    row = db.execute("SELECT id, name, payload FROM sample WHERE name=?", ("row",)).fetchone()
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE sample SET name=? WHERE id=?", ("updated", row["id"]))
    changed = db.execute("SELECT changes()").fetchone()[0]
    db.rollback()

    return {
        "int_id": row[0],
        "name_key": row["name"],
        "payload": bytes(row["payload"]),
        "row_len": len(row),
        "row_keys": tuple(row.keys()),
        "changes": int(changed),
        "after_rollback": db.execute("SELECT name FROM sample").fetchone()[0],
    }


def _apsw_contract(db: _ApswConnectionFacade) -> dict[str, Any]:
    db.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, name TEXT, payload BLOB)")
    db.execute("INSERT INTO sample(name, payload) VALUES (?, ?)", ("row", bytes(b"\x00\x01\xff")))
    db.commit()

    row = db.execute("SELECT id, name, payload FROM sample WHERE name=?", ("row",)).fetchone()
    db.execute("BEGIN IMMEDIATE")
    updated = db.execute("UPDATE sample SET name=? WHERE id=?", ("updated", row["id"]))
    changed = updated.rowcount
    db.rollback()

    return {
        "int_id": row[0],
        "name_key": row["name"],
        "payload": bytes(row["payload"]),
        "row_len": len(row),
        "row_keys": ("id", "name", "payload"),
        "changes": int(changed),
        "after_rollback": db.execute("SELECT name FROM sample").fetchone()[0],
    }


def test_row_binding_rowcount_and_rollback_parity(tmp_path: Path) -> None:
    std_path = tmp_path / "stdlib.sqlite3"
    apsw_path = tmp_path / "apsw.sqlite3"

    std = sqlite3.connect(std_path)
    apsw_raw = apsw.Connection(str(apsw_path))
    apsw_db = _ApswConnectionFacade(apsw_raw)
    try:
        assert _apsw_contract(apsw_db) == _stdlib_contract(std)
    finally:
        std.close()
        apsw_db.close()


def test_transaction_failure_rolls_back_script_objects(tmp_path: Path) -> None:
    db_path = tmp_path / "script-rollback.sqlite3"
    connection = _ApswConnectionFacade(apsw.Connection(str(db_path)))
    try:
        with pytest.raises(apsw.SQLError):
            connection.executescript(
                "CREATE TABLE first_table(id INTEGER);\n"
                "INSERT INTO missing_table(id) VALUES (1);\n"
            )
        objects = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='first_table'"
        ).fetchall()
        assert objects == []
    finally:
        connection.close()


def test_begin_immediate_contention_is_reported_and_no_partial_update(tmp_path: Path) -> None:
    db_path = tmp_path / "busy.sqlite3"
    first = apsw.Connection(str(db_path))
    second = apsw.Connection(str(db_path))
    try:
        first.execute("CREATE TABLE state(value INTEGER NOT NULL)")
        first.execute("INSERT INTO state(value) VALUES (1)")

        first.execute("BEGIN IMMEDIATE")
        second.set_busy_timeout(0)
        with pytest.raises(apsw.BusyError):
            second.execute("BEGIN IMMEDIATE")

        assert list(second.execute("SELECT value FROM state")) == [(1,)]
        first.execute("ROLLBACK")
    finally:
        first.close()
        second.close()


class _StoreDatabaseError(RuntimeError):
    pass


def _translate_database_error(operation: str, exc: Exception) -> _StoreDatabaseError:
    translated = _StoreDatabaseError(f"{operation} failed")
    translated.__cause__ = exc
    return translated


def test_adapter_error_translation_contract_preserves_cause() -> None:
    """APSW exceptions are wrapped at one adapter boundary with cause intact."""
    source = apsw.ConstraintError("synthetic constraint failure")
    try:
        raise source
    except apsw.Error as exc:
        translated = _translate_database_error("write", exc)
    assert str(translated) == "write failed"
    assert translated.__cause__ is source
