"""Project-owned APSW connection adapter for synthetic validation.

This module is intentionally isolated from SQLiteStore/Writer/Runtime. It owns
one APSW connection and exposes a small, stable DB-API-like surface without
pretending to be sqlite3.Connection or sqlite3.Row.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Sequence

import apsw

from ai_kiwoom_gateway.errors import DatabaseOperationError


class DatabaseError(DatabaseOperationError):
    """Project-owned database error preserving the native APSW exception."""


class DatabaseClosedError(DatabaseError):
    """Raised when an operation is attempted after adapter close."""


@dataclass(frozen=True)
class Row:
    """Immutable row supporting positional and column-name lookup."""

    _columns: tuple[str, ...]
    _values: tuple[Any, ...]

    def __post_init__(self) -> None:
        if len(self._columns) != len(self._values):
            raise ValueError("column/value count mismatch")
        if len(set(self._columns)) != len(self._columns):
            raise ValueError("duplicate column names are not supported")

    def __getitem__(self, key: int | str) -> Any:
        if isinstance(key, str):
            try:
                key = self._columns.index(key)
            except ValueError as exc:
                raise KeyError(key) from exc
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def keys(self) -> list[str]:
        return list(self._columns)


class Cursor:
    """Cursor facade with deterministic description and affected-row count."""

    def __init__(self, connection: "APSWConnectionAdapter") -> None:
        self._connection = connection
        self._raw: apsw.Cursor | None = None
        self._columns: tuple[str, ...] = ()
        self.rowcount = -1

    @property
    def description(self) -> tuple[tuple[str, None, None, None, None, None, None], ...] | None:
        if not self._columns:
            return None
        return tuple((name, None, None, None, None, None, None) for name in self._columns)

    def execute(self, sql: str, bindings: Sequence[Any] = ()) -> "Cursor":
        raw = self._connection._execute_raw(sql, bindings)
        self._raw = raw
        try:
            description = raw.getdescription()
        except apsw.ExecutionCompleteError:
            description = None
        self._columns = tuple(column[0] for column in description) if description else ()
        # changes() is the number of rows changed by the most recent DML on this
        # connection. Capture it immediately after this statement.
        self.rowcount = int(self._connection._raw.changes())
        return self

    def fetchone(self) -> Row | None:
        self._connection._ensure_open()
        if self._raw is None:
            raise RuntimeError("execute() must be called before fetchone()")
        if not self._columns:
            return None
        try:
            values = self._raw.fetchone()
            return None if values is None else Row(self._columns, tuple(values))
        except apsw.Error as exc:
            raise self._connection._translate(exc) from exc

    def fetchall(self) -> list[Row]:
        self._connection._ensure_open()
        if self._raw is None:
            raise RuntimeError("execute() must be called before fetchall()")
        if not self._columns:
            return []
        try:
            return [Row(self._columns, tuple(values)) for values in self._raw.fetchall()]
        except apsw.Error as exc:
            raise self._connection._translate(exc) from exc


class APSWConnectionAdapter:
    """Own exactly one APSW connection; never reopens by database pathname."""

    def __init__(self, connection: apsw.Connection) -> None:
        if not isinstance(connection, apsw.Connection):
            raise TypeError("connection must be an apsw.Connection")
        self._raw = connection
        self._closed = False
        self._close_count = 0
        self._busy_timeout_ms: int | None = None

    @classmethod
    def open_synthetic(cls, database: str) -> "APSWConnectionAdapter":
        """Open a caller-supplied synthetic DB path; never used by runtime."""
        return cls(apsw.Connection(database))

    @property
    def is_closed(self) -> bool:
        return self._closed

    def set_busy_timeout(self, milliseconds: int) -> None:
        """Configure SQLite busy timeout on this owned connection."""
        self._ensure_open()
        if milliseconds < 0:
            raise ValueError("busy timeout must be non-negative")
        self._raw.set_busy_timeout(milliseconds)
        self._busy_timeout_ms = milliseconds

    @property
    def busy_timeout_ms(self) -> int | None:
        """Configured busy timeout, tracked by this adapter at the API boundary."""
        self._ensure_open()
        return self._busy_timeout_ms

    @property
    def close_count(self) -> int:
        return self._close_count

    @property
    def in_transaction(self) -> bool:
        self._ensure_open()
        return not self._raw.get_autocommit()

    @property
    def raw_connection_identity(self) -> int:
        """Diagnostic identity for tests; do not expose raw connection to callers."""
        self._ensure_open()
        return id(self._raw)

    def _ensure_open(self) -> None:
        if self._closed:
            raise DatabaseClosedError("database adapter is closed")

    def _translate(self, exc: apsw.Error) -> DatabaseError:
        return DatabaseError(str(exc))

    def _execute_with_translation(self, sql: str) -> None:
        self._ensure_open()
        try:
            self._raw.execute(sql)
        except apsw.Error as exc:
            raise self._translate(exc) from exc

    def _execute_raw(self, sql: str, bindings: Sequence[Any] = ()) -> apsw.Cursor:
        self._ensure_open()
        try:
            cursor = self._raw.cursor()
            cursor.execute(sql, tuple(bindings))
            return cursor
        except apsw.Error as exc:
            raise self._translate(exc) from exc

    def execute(self, sql: str, bindings: Sequence[Any] = ()) -> Cursor:
        cursor = Cursor(self)
        return cursor.execute(sql, bindings)

    def cursor(self) -> Cursor:
        self._ensure_open()
        return Cursor(self)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any]]) -> None:
        self._ensure_open()
        try:
            self._raw.executemany(sql, rows)
        except apsw.Error as exc:
            raise self._translate(exc) from exc

    def executescript(self, script: str) -> None:
        """Execute statements in order, preserving SQLite autocommit semantics.

        Does not add an implicit transaction. A completed earlier statement
        remains committed if a later statement fails while autocommit is on.
        """
        self._ensure_open()
        # APSW exposes Connection.execute() rather than sqlite3's
        # executescript(). Execute complete statements sequentially without
        # introducing an implicit transaction, preserving autocommit behavior.
        import sqlite3

        pending = ""
        try:
            for line in script.splitlines(keepends=True):
                pending += line
                if sqlite3.complete_statement(pending):
                    statement = pending.strip()
                    pending = ""
                    if statement:
                        self._raw.execute(statement)
            if pending.strip():
                raise ValueError("incomplete SQL script")
        except apsw.Error as exc:
            raise self._translate(exc) from exc

    def commit(self) -> None:
        self._ensure_open()
        if self._raw.get_autocommit():
            return
        self._execute_with_translation("COMMIT")

    def rollback(self) -> None:
        self._ensure_open()
        if self._raw.get_autocommit():
            return
        self._execute_with_translation("ROLLBACK")

    @staticmethod
    def blob(value: bytes | bytearray | memoryview) -> bytes:
        """Return immutable bytes accepted by APSW for BLOB binding."""
        return bytes(value)

    def close(self) -> None:
        if self._closed:
            return
        self._raw.close()
        self._closed = True
        self._close_count += 1

    def __enter__(self) -> "APSWConnectionAdapter":
        self._ensure_open()
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if exc_type is not None:
            self.rollback()
        self.close()
