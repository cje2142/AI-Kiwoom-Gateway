from __future__ import annotations

import hashlib

import apsw
import pytest

from ai_kiwoom_gateway.storage.apsw_adapter import (
    APSWConnectionAdapter,
    DatabaseClosedError,
    DatabaseError,
)


def _db(tmp_path, name="synthetic.sqlite3"):
    return APSWConnectionAdapter.open_synthetic(str(tmp_path / name))


def test_row_contract_positional_named_null_and_order(tmp_path):
    db = _db(tmp_path)
    try:
        row = db.execute("SELECT 7 AS number, NULL AS null_value, 'x' AS label").fetchone()
        assert row is not None
        assert row[0] == row["number"] == 7
        assert row[1] is None and row["null_value"] is None
        assert row[2] == row["label"] == "x"
        assert row.keys() == ["number", "null_value", "label"]
        assert tuple(row) == (7, None, "x")
        assert len(row) == 3
    finally:
        db.close()


def test_blob_roundtrip_and_digest(tmp_path):
    db = _db(tmp_path)
    payload = b"\x00\x01\xffAPSW-adapter"
    digest = hashlib.sha256(payload).hexdigest()
    try:
        db.execute("CREATE TABLE blob_test(payload BLOB NOT NULL, digest TEXT NOT NULL)")
        db.execute(
            "INSERT INTO blob_test VALUES (?, ?)",
            (db.blob(memoryview(payload)), digest),
        )
        row = db.execute("SELECT payload,digest FROM blob_test").fetchone()
        assert row is not None
        assert bytes(row["payload"]) == payload
        assert hashlib.sha256(bytes(row["payload"])).hexdigest() == row["digest"] == digest
    finally:
        db.close()


def test_rowcount_reports_statement_affected_rows_for_cas(tmp_path):
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE cursor_state(id TEXT PRIMARY KEY, seq INTEGER NOT NULL)")
        db.execute("INSERT INTO cursor_state VALUES (?, ?)", ("provider", 4))
        updated = db.execute(
            "UPDATE cursor_state SET seq=? WHERE id=? AND seq=?",
            (5, "provider", 4),
        )
        assert updated.rowcount == 1
        missed = db.execute(
            "UPDATE cursor_state SET seq=? WHERE id=? AND seq=?",
            (6, "provider", 4),
        )
        assert missed.rowcount == 0
        assert db.execute("SELECT seq FROM cursor_state").fetchone()[0] == 5
    finally:
        db.close()


def test_explicit_begin_immediate_commit_and_rollback(tmp_path):
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE tx_test(value INTEGER)")
        db.execute("BEGIN IMMEDIATE")
        assert db.in_transaction
        db.execute("INSERT INTO tx_test VALUES (1)")
        db.commit()
        assert not db.in_transaction
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO tx_test VALUES (2)")
        db.rollback()
        assert not db.in_transaction
        assert db.execute("SELECT value FROM tx_test ORDER BY value").fetchall()[0][0] == 1
        assert len(db.execute("SELECT value FROM tx_test").fetchall()) == 1
    finally:
        db.close()


def test_constraint_translation_preserves_native_cause(tmp_path):
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE unique_test(value TEXT UNIQUE)")
        db.execute("INSERT INTO unique_test VALUES (?)", ("same",))
        with pytest.raises(DatabaseError) as caught:
            db.execute("INSERT INTO unique_test VALUES (?)", ("same",))
        assert isinstance(caught.value.__cause__, apsw.ConstraintError)
    finally:
        db.close()


def test_failed_statement_during_explicit_transaction_requires_rollback(tmp_path):
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE failure_test(value INTEGER CHECK(value > 0))")
        db.execute("BEGIN IMMEDIATE")
        with pytest.raises(DatabaseError):
            db.execute("INSERT INTO failure_test VALUES (?)", (-1,))
        assert db.in_transaction
        db.rollback()
        assert not db.in_transaction
        assert db.execute("SELECT COUNT(*) FROM failure_test").fetchone()[0] == 0
    finally:
        db.close()


def test_executescript_preserves_partial_autocommit_behavior(tmp_path):
    db = _db(tmp_path)
    try:
        with pytest.raises(DatabaseError):
            db.executescript(
                "CREATE TABLE first_statement(id INTEGER);\n"
                "INSERT INTO missing_table(id) VALUES (1);\n"
            )
        assert db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='first_statement'"
        ).fetchone()[0] == 1
        assert not db.in_transaction
    finally:
        db.close()


def test_single_connection_identity_and_close_once(tmp_path):
    db = _db(tmp_path)
    identity = db.raw_connection_identity
    assert identity == db.raw_connection_identity
    db.close()
    db.close()
    assert db.is_closed
    assert db.close_count == 1
    with pytest.raises(DatabaseClosedError):
        db.execute("SELECT 1")
    with pytest.raises(DatabaseClosedError):
        _ = db.in_transaction


def test_context_manager_rolls_back_exception_and_closes(tmp_path):
    db = _db(tmp_path)
    with pytest.raises(RuntimeError):
        with db:
            db.execute("CREATE TABLE context_test(value INTEGER)")
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO context_test VALUES (1)")
            raise RuntimeError("synthetic failure")
    assert db.is_closed


def test_cas_update_rowcount_is_one_for_matching_single_row(tmp_path):
    """The CAS UPDATE itself affects exactly one row when its predicate matches."""
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE cas_target(id TEXT PRIMARY KEY, seq INTEGER NOT NULL)")
        db.execute("INSERT INTO cas_target VALUES (?, ?)", ("provider-A", 12))

        result = db.execute(
            "UPDATE cas_target SET seq=? WHERE id=? AND seq=?",
            (13, "provider-A", 12),
        )

        assert result.rowcount == 1
        assert db.execute(
            "SELECT seq FROM cas_target WHERE id=?",
            ("provider-A",),
        ).fetchone()[0] == 13
    finally:
        db.close()


def test_cas_update_rowcount_is_zero_when_compare_value_mismatches(tmp_path):
    """A stale expected sequence must not update the target row."""
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE cas_target(id TEXT PRIMARY KEY, seq INTEGER NOT NULL)")
        db.execute("INSERT INTO cas_target VALUES (?, ?)", ("provider-A", 13))

        result = db.execute(
            "UPDATE cas_target SET seq=? WHERE id=? AND seq=?",
            (14, "provider-A", 12),
        )

        assert result.rowcount == 0
        assert db.execute(
            "SELECT seq FROM cas_target WHERE id=?",
            ("provider-A",),
        ).fetchone()[0] == 13
    finally:
        db.close()


def test_cas_rowcount_is_not_inflated_by_trigger_writes_to_other_table(tmp_path):
    """Trigger side effects on another table must not inflate CAS rowcount."""
    db = _db(tmp_path)
    try:
        db.execute("CREATE TABLE cas_target(id TEXT PRIMARY KEY, seq INTEGER NOT NULL)")
        db.execute(
            "CREATE TABLE cas_audit(audit_id INTEGER PRIMARY KEY, target_id TEXT, old_seq INTEGER, new_seq INTEGER)"
        )
        db.execute(
            "CREATE TRIGGER cas_target_audit AFTER UPDATE ON cas_target "
            "BEGIN "
            "INSERT INTO cas_audit(target_id,old_seq,new_seq) "
            "VALUES (OLD.id,OLD.seq,NEW.seq); "
            "INSERT INTO cas_audit(target_id,old_seq,new_seq) "
            "VALUES (OLD.id,OLD.seq,NEW.seq); "
            "INSERT INTO cas_audit(target_id,old_seq,new_seq) "
            "VALUES (OLD.id,OLD.seq,NEW.seq); "
            "END"
        )
        db.execute("INSERT INTO cas_target VALUES (?, ?)", ("provider-A", 20))

        matched = db.execute(
            "UPDATE cas_target SET seq=? WHERE id=? AND seq=?",
            (21, "provider-A", 20),
        )

        assert matched.rowcount == 1
        assert db.execute("SELECT COUNT(*) FROM cas_audit").fetchone()[0] == 3
        assert db.execute(
            "SELECT seq FROM cas_target WHERE id=?",
            ("provider-A",),
        ).fetchone()[0] == 21

        missed = db.execute(
            "UPDATE cas_target SET seq=? WHERE id=? AND seq=?",
            (22, "provider-A", 20),
        )

        assert missed.rowcount == 0
        assert db.execute("SELECT COUNT(*) FROM cas_audit").fetchone()[0] == 3
        assert db.execute(
            "SELECT seq FROM cas_target WHERE id=?",
            ("provider-A",),
        ).fetchone()[0] == 21
    finally:
        db.close()


def test_production_store_and_allocator_accept_actual_adapter_object_identity(tmp_path):
    """Inject the maintained adapter object into both production constructors.

    This is a constructor/identity contract probe only. The current production
    methods still catch sqlite3.Error and use sqlite3.Binary; therefore full
    Store I/O is intentionally not claimed by this test.
    """
    import sqlite3

    from ai_kiwoom_gateway.storage.apsw_adapter import APSWConnectionAdapter
    from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
    from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

    adapter = APSWConnectionAdapter.open_synthetic(str(tmp_path / "identity-injection.sqlite3"))
    store = SQLiteStore(adapter)  # type: ignore[arg-type]
    allocator = StoreSequenceAllocator(adapter, range_size=2)  # type: ignore[arg-type]

    try:
        assert store.connection is adapter
        assert allocator._connection is adapter
        assert store.connection is allocator._connection
        assert isinstance(adapter._raw, apsw.Connection)

        # The current production modules are not yet migrated: they still
        # explicitly depend on sqlite3 exception and Binary semantics.
        assert issubclass(sqlite3.Error, Exception)
        assert not isinstance(adapter, sqlite3.Connection)
        assert not isinstance(adapter, sqlite3.Error)
    finally:
        adapter.close()
