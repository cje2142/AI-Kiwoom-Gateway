"""Durable, synthetic-safe state for the bounded Issue #22 market feed.

This module performs no provider/network I/O. Callers must reserve an attempt
before making a provider request; the reservation is intentionally conservative
and remains counted if the process crashes before dispatch.
"""
from __future__ import annotations

import math
import sqlite3
import time
from pathlib import Path


SCHEMA_VERSION = 1
DEFAULT_MARKET_REQUEST_LIMIT = 36
DEFAULT_REQUEST_WINDOW_SECONDS = 3600.0
_ALLOWED_MARKETS = frozenset({"KOSPI", "KOSDAQ"})
_ALLOWED_ENDPOINTS = frozenset({"ka90005", "ka20001", "ka10051"})


class MarketFeedStateError(RuntimeError):
    """Base error for fail-closed market-feed state operations."""


class MarketRequestBudgetExceeded(MarketFeedStateError):
    """The rolling request-attempt budget is exhausted."""


class DuplicateMarketRequestAttempt(MarketFeedStateError):
    """An attempt identifier was reused; callers must stop rather than guess."""


class ProducerLeaseConflict(MarketFeedStateError):
    """Another producer owns an unexpired lease."""


class CursorCheckpointError(MarketFeedStateError):
    """A durable consumer cursor cannot safely be initialized or advanced."""


class MarketFeedStateStore:
    """Persist request budget, producer lease, and consumer cursor in a sidecar DB.

    The source Raw-capture database must remain a separate file. The Consumer
    opens that source database read-only and writes its resume checkpoint here.
    Existing state DBs are schema-checked, never silently initialized/migrated.
    """

    def __init__(self, database_path: str | Path, *, busy_timeout_seconds: float = 2.0) -> None:
        if not math.isfinite(busy_timeout_seconds) or busy_timeout_seconds <= 0:
            raise ValueError("busy_timeout_seconds must be finite and positive")
        self.database_path = Path(database_path).expanduser().resolve()
        self.busy_timeout_seconds = float(busy_timeout_seconds)
        if not self.database_path.parent.is_dir():
            raise FileNotFoundError("market-feed state directory does not exist")

        existed_before_open = self.database_path.exists()
        if existed_before_open:
            connection = self._connect_existing()
            try:
                self._verify_schema(connection)
            finally:
                connection.close()
        else:
            self._initialize_new_database()
            connection = self._connect_existing()
            try:
                self._verify_schema(connection)
            finally:
                connection.close()

    def _connect_existing(self) -> sqlite3.Connection:
        if not self.database_path.is_file():
            raise FileNotFoundError("market-feed state database is missing")
        # mode=rw refuses to create a new, empty database if the state file
        # disappeared; losing the ledger must fail closed rather than reset it.
        connection = sqlite3.connect(
            self.database_path.as_uri() + "?mode=rw",
            uri=True,
            timeout=self.busy_timeout_seconds,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute(
            f"PRAGMA busy_timeout = {int(self.busy_timeout_seconds * 1000)}"
        )
        return connection

    def _initialize_new_database(self) -> None:
        connection = sqlite3.connect(
            str(self.database_path),
            timeout=self.busy_timeout_seconds,
            isolation_level=None,
        )
        try:
            connection.execute(
                f"PRAGMA busy_timeout = {int(self.busy_timeout_seconds * 1000)}"
            )
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "CREATE TABLE state_schema (version INTEGER NOT NULL)"
            )
            connection.execute(
                """CREATE TABLE market_request_attempt (
                    attempt_id TEXT PRIMARY KEY,
                    requested_at_epoch REAL NOT NULL,
                    owner_id TEXT NOT NULL,
                    market TEXT NOT NULL,
                    endpoint TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE producer_lease (
                    lease_key TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    lease_until_epoch REAL NOT NULL,
                    updated_at_epoch REAL NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE consumer_cursor_checkpoint (
                    consumer_id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    store_sequence INTEGER NOT NULL CHECK (store_sequence >= 0),
                    updated_at_epoch REAL NOT NULL
                )"""
            )
            connection.execute(
                "INSERT INTO state_schema(version) VALUES (?)",
                (SCHEMA_VERSION,),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _verify_schema(connection: sqlite3.Connection) -> None:
        required_columns = {
            "state_schema": {"version"},
            "market_request_attempt": {
                "attempt_id", "requested_at_epoch", "owner_id", "market", "endpoint",
            },
            "producer_lease": {
                "lease_key", "owner_id", "lease_until_epoch", "updated_at_epoch",
            },
            "consumer_cursor_checkpoint": {
                "consumer_id", "source_id", "store_sequence", "updated_at_epoch",
            },
        }
        try:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if not set(required_columns).issubset(tables):
                raise MarketFeedStateError("market-feed state schema is incomplete")
            for table, required in required_columns.items():
                present = {
                    str(row["name"])
                    for row in connection.execute(
                        f"PRAGMA table_info({table})"
                    ).fetchall()
                }
                if not required.issubset(present):
                    raise MarketFeedStateError(
                        f"market-feed state schema is incompatible: {table}"
                    )
            versions = connection.execute(
                "SELECT version FROM state_schema"
            ).fetchall()
            if len(versions) != 1 or int(versions[0]["version"]) != SCHEMA_VERSION:
                raise MarketFeedStateError("market-feed state schema version is unsupported")
        except sqlite3.Error as exc:
            raise MarketFeedStateError("market-feed state database is not readable") from exc

    @staticmethod
    def _finite_epoch(value: float | None, *, field: str) -> float:
        if value is None:
            return time.time()
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{field} must be a finite epoch value")
        result = float(value)
        if not math.isfinite(result) or result < 0:
            raise ValueError(f"{field} must be a finite non-negative epoch value")
        return result

    @staticmethod
    def _identifier(value: str, *, field: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError(f"{field} must be a non-empty string of at most 200 characters")
        return value.strip()

    def reserve_market_request_attempt(
        self,
        *,
        attempt_id: str,
        owner_id: str,
        market: str,
        endpoint: str,
        at_epoch: float | None = None,
        max_attempts: int = DEFAULT_MARKET_REQUEST_LIMIT,
        window_seconds: float = DEFAULT_REQUEST_WINDOW_SECONDS,
    ) -> int:
        """Durably reserve one request slot before dispatch; return window usage.

        A reservation counts even if the caller later crashes before sending the
        request. Use a fresh, unique attempt_id for each intended network attempt.
        """
        attempt_id = self._identifier(attempt_id, field="attempt_id")
        owner_id = self._identifier(owner_id, field="owner_id")
        if market not in _ALLOWED_MARKETS or endpoint not in _ALLOWED_ENDPOINTS:
            raise ValueError("market/endpoint is outside the approved read-only scope")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            raise ValueError("window_seconds must be finite and positive")
        now = self._finite_epoch(at_epoch, field="at_epoch")
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            lease = connection.execute(
                """SELECT owner_id, lease_until_epoch FROM producer_lease
                   WHERE lease_key = 'market-feed'"""
            ).fetchone()
            if lease is None or str(lease["owner_id"]) != owner_id:
                raise ProducerLeaseConflict(
                    "request reservation requires the current producer lease"
                )
            if connection.execute(
                "SELECT 1 FROM market_request_attempt WHERE attempt_id = ?",
                (attempt_id,),
            ).fetchone() is not None:
                raise DuplicateMarketRequestAttempt("request attempt ID was already reserved")
            latest = connection.execute(
                "SELECT MAX(requested_at_epoch) AS latest FROM market_request_attempt"
            ).fetchone()["latest"]
            # A backwards system clock must not make recent attempts disappear
            # from the window; conservatively anchor to the latest recorded time.
            effective_now = max(now, float(latest)) if latest is not None else now
            if float(lease["lease_until_epoch"]) <= effective_now:
                raise ProducerLeaseConflict(
                    "request reservation requires the current producer lease"
                )
            cutoff = effective_now - float(window_seconds)
            used = int(connection.execute(
                """SELECT COUNT(*) FROM market_request_attempt
                   WHERE requested_at_epoch > ? AND requested_at_epoch <= ?""",
                (cutoff, effective_now),
            ).fetchone()[0])
            if used >= max_attempts:
                raise MarketRequestBudgetExceeded(
                    f"rolling request budget exhausted ({used}/{max_attempts})"
                )
            connection.execute(
                """INSERT INTO market_request_attempt(
                       attempt_id, requested_at_epoch, owner_id, market, endpoint
                   ) VALUES (?, ?, ?, ?, ?)""",
                (attempt_id, effective_now, owner_id, market, endpoint),
            )
            connection.commit()
            return used + 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def request_attempts_in_window(
        self,
        *,
        at_epoch: float | None = None,
        window_seconds: float = DEFAULT_REQUEST_WINDOW_SECONDS,
    ) -> int:
        now = self._finite_epoch(at_epoch, field="at_epoch")
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            raise ValueError("window_seconds must be finite and positive")
        connection = self._connect_existing()
        try:
            latest = connection.execute(
                "SELECT MAX(requested_at_epoch) AS latest FROM market_request_attempt"
            ).fetchone()["latest"]
            effective_now = max(now, float(latest)) if latest is not None else now
            return int(connection.execute(
                """SELECT COUNT(*) FROM market_request_attempt
                   WHERE requested_at_epoch > ? AND requested_at_epoch <= ?""",
                (effective_now - float(window_seconds), effective_now),
            ).fetchone()[0])
        finally:
            connection.close()

    def acquire_producer_lease(
        self,
        *,
        owner_id: str,
        at_epoch: float | None = None,
        lease_seconds: float = 3600.0,
    ) -> float:
        owner_id = self._identifier(owner_id, field="owner_id")
        now = self._finite_epoch(at_epoch, field="at_epoch")
        if not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("lease_seconds must be finite and positive")
        lease_until = now + float(lease_seconds)
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT owner_id, lease_until_epoch FROM producer_lease WHERE lease_key = 'market-feed'"
            ).fetchone()
            if row is not None and row["owner_id"] != owner_id and float(row["lease_until_epoch"]) > now:
                raise ProducerLeaseConflict("another market-feed producer owns an active lease")
            connection.execute(
                """INSERT INTO producer_lease(
                       lease_key, owner_id, lease_until_epoch, updated_at_epoch
                   ) VALUES ('market-feed', ?, ?, ?)
                   ON CONFLICT(lease_key) DO UPDATE SET
                       owner_id = excluded.owner_id,
                       lease_until_epoch = excluded.lease_until_epoch,
                       updated_at_epoch = excluded.updated_at_epoch""",
                (owner_id, lease_until, now),
            )
            connection.commit()
            return lease_until
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def heartbeat_producer_lease(
        self,
        *,
        owner_id: str,
        at_epoch: float | None = None,
        lease_seconds: float = 30.0,
    ) -> float:
        owner_id = self._identifier(owner_id, field="owner_id")
        now = self._finite_epoch(at_epoch, field="at_epoch")
        if not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("lease_seconds must be finite and positive")
        lease_until = now + float(lease_seconds)
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """UPDATE producer_lease
                   SET lease_until_epoch = ?, updated_at_epoch = ?
                   WHERE lease_key = 'market-feed' AND owner_id = ?
                     AND lease_until_epoch > ?""",
                (lease_until, now, owner_id, now),
            )
            if cursor.rowcount != 1:
                raise ProducerLeaseConflict("producer lease is missing, expired, or owned elsewhere")
            connection.commit()
            return lease_until
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def release_producer_lease(self, *, owner_id: str) -> bool:
        owner_id = self._identifier(owner_id, field="owner_id")
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "DELETE FROM producer_lease WHERE lease_key = 'market-feed' AND owner_id = ?",
                (owner_id,),
            )
            connection.commit()
            return cursor.rowcount == 1
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def load_or_initialize_cursor(
        self,
        *,
        consumer_id: str,
        source_id: str,
        start_after_sequence: int,
        at_epoch: float | None = None,
    ) -> int:
        consumer_id = self._identifier(consumer_id, field="consumer_id")
        source_id = self._identifier(source_id, field="source_id")
        if (
            isinstance(start_after_sequence, bool)
            or not isinstance(start_after_sequence, int)
            or start_after_sequence < 0
        ):
            raise ValueError("start_after_sequence must be an explicit non-negative integer")
        now = self._finite_epoch(at_epoch, field="at_epoch")
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT source_id, store_sequence
                   FROM consumer_cursor_checkpoint WHERE consumer_id = ?""",
                (consumer_id,),
            ).fetchone()
            if row is not None:
                if str(row["source_id"]) != source_id:
                    raise CursorCheckpointError(
                        "consumer checkpoint belongs to a different source"
                    )
                connection.commit()
                return int(row["store_sequence"])
            connection.execute(
                """INSERT INTO consumer_cursor_checkpoint(
                       consumer_id, source_id, store_sequence, updated_at_epoch
                   ) VALUES (?, ?, ?, ?)""",
                (consumer_id, source_id, start_after_sequence, now),
            )
            connection.commit()
            return start_after_sequence
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def advance_cursor(
        self,
        *,
        consumer_id: str,
        source_id: str,
        store_sequence: int,
        at_epoch: float | None = None,
    ) -> int:
        consumer_id = self._identifier(consumer_id, field="consumer_id")
        source_id = self._identifier(source_id, field="source_id")
        if isinstance(store_sequence, bool) or not isinstance(store_sequence, int) or store_sequence < 0:
            raise ValueError("store_sequence must be a non-negative integer")
        now = self._finite_epoch(at_epoch, field="at_epoch")
        connection = self._connect_existing()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """SELECT source_id, store_sequence
                   FROM consumer_cursor_checkpoint WHERE consumer_id = ?""",
                (consumer_id,),
            ).fetchone()
            if row is None:
                raise CursorCheckpointError("consumer cursor has not been initialized")
            if str(row["source_id"]) != source_id:
                raise CursorCheckpointError("consumer checkpoint belongs to a different source")
            current = int(row["store_sequence"])
            if store_sequence < current:
                raise CursorCheckpointError("consumer cursor cannot move backwards")
            connection.execute(
                """UPDATE consumer_cursor_checkpoint
                   SET store_sequence = ?, updated_at_epoch = ?
                   WHERE consumer_id = ?""",
                (store_sequence, now, consumer_id),
            )
            connection.commit()
            return store_sequence
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_cursor(self, *, consumer_id: str, source_id: str) -> int:
        consumer_id = self._identifier(consumer_id, field="consumer_id")
        source_id = self._identifier(source_id, field="source_id")
        connection = self._connect_existing()
        try:
            row = connection.execute(
                """SELECT source_id, store_sequence
                   FROM consumer_cursor_checkpoint WHERE consumer_id = ?""",
                (consumer_id,),
            ).fetchone()
            if row is None:
                raise CursorCheckpointError("consumer cursor has not been initialized")
            if str(row["source_id"]) != source_id:
                raise CursorCheckpointError("consumer checkpoint belongs to a different source")
            return int(row["store_sequence"])
        finally:
            connection.close()
