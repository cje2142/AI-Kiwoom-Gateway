"""Structural database protocols shared by stdlib SQLite and APSW adapter."""

from __future__ import annotations

from typing import Any, Protocol, Sequence, runtime_checkable


class StorageCursorProtocol(Protocol):
    rowcount: int

    def execute(
        self, sql: str, parameters: Sequence[Any] = ()
    ) -> "StorageCursorProtocol": ...

    def fetchone(self) -> Any | None: ...

    def fetchall(self) -> list[Any]: ...


@runtime_checkable
class StorageConnectionProtocol(Protocol):
    """Minimal connection surface consumed by Store and sequence allocator."""

    def execute(
        self, sql: str, parameters: Sequence[Any] = ()
    ) -> StorageCursorProtocol: ...

    def cursor(self) -> StorageCursorProtocol: ...

    def executescript(self, script: str) -> Any: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...

    def close(self) -> None: ...
