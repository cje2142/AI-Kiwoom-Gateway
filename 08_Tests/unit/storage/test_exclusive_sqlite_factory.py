from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
    ApprovedExistingDatabaseTarget,
    ApprovedNewDatabaseTarget,
    WindowsExclusiveAPSWDatabaseFactory,
    open_approved_existing_database,
)


def capability(path: Path, volume: str = "VOL-TEST") -> ApprovedNewDatabaseTarget:
    return ApprovedNewDatabaseTarget(
        canonical_path=str(path),
        approved_volume_identity=volume,
        environment="SYNTHETIC",
        authorization_id="SYNTHETIC-TEST-ONLY",
    )


def existing_capability(path: Path, volume: str) -> ApprovedExistingDatabaseTarget:
    return ApprovedExistingDatabaseTarget(
        canonical_path=str(path),
        approved_volume_identity=volume,
        environment="SYNTHETIC",
        database_open_authorization_id="SYNTHETIC-GATE-A-TEST-ONLY",
        schema_version="0.2",
    )


def test_capability_rejects_missing_or_invalid_fields(tmp_path):
    with pytest.raises(ValueError, match="required"):
        ApprovedNewDatabaseTarget(str(tmp_path / "db.sqlite3"), "", "SYNTHETIC", "x")
    with pytest.raises(ValueError, match="explicit"):
        ApprovedNewDatabaseTarget(str(tmp_path / "db.sqlite3"), "VOL-TEST", "", "x")


def test_existing_database_attachment_is_blocked_until_gate_a():
    with pytest.raises(StorageError, match="Gate A"):
        open_approved_existing_database("anything")


@pytest.mark.skipif(os.name != "nt", reason="Windows CREATE_NEW + SQLite HANDLE identity only")
def test_factory_creates_exclusive_apsw_store_and_allocator_on_one_connection():
    target = Path(gettempdir()) / f"storage-factory-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(target.parent))
    approved = capability(target, volume)
    resources = factory.create_new_resources(approved, timeout=2.5, range_size=3)
    try:
        assert resources.store.connection is resources.connection
        assert resources.allocator._connection is resources.connection
        assert resources.connection.busy_timeout_ms == 2500

        schema = Path("04_Core/storage/schema_v0.2.sql")
        resources.store.initialize_schema(schema, expected_version="0.2")
        assert asyncio.run(resources.allocator.next_sequence()) == 1
        assert asyncio.run(resources.allocator.next_sequence()) == 2
        assert not resources.connection.in_transaction
        assert resources.connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert target.is_file()

        with pytest.raises(FileExistsError):
            factory.create_new_resources(approved)
        # range_size=3 reserves 1..3; the durable next range starts at 4.
        assert resources.connection.execute("SELECT next_value FROM sequence_allocator WHERE name='store_sequence'").fetchone()[0] == 4
    finally:
        resources.close()
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows volume identity validation only")
def test_factory_rejects_wrong_volume_without_creating_file():
    target = Path(gettempdir()) / f"storage-wrong-volume-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    with pytest.raises(StorageError, match="volume"):
        factory.create_new_resources(capability(target, "WRONG-VOLUME"))
    assert not target.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows CREATE_NEW collision semantics only")
def test_factory_existing_target_is_never_overwritten_or_attached():
    target = Path(gettempdir()) / f"storage-existing-{uuid4().hex}.sqlite3"
    original = b"preserve-existing-file"
    target.write_bytes(original)
    try:
        factory = WindowsExclusiveAPSWDatabaseFactory()
        approved = capability(target, factory._inspector.volume_identity(str(target.parent)))
        with pytest.raises(FileExistsError):
            factory.create_new_resources(approved)
        assert target.read_bytes() == original
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows existing-file HANDLE identity only")
def test_factory_opens_only_exact_existing_gate_a_database_without_create():
    target = Path(gettempdir()) / f"storage-open-existing-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(target.parent))
    try:
        created = factory.create_new_resources(capability(target, volume))
        try:
            schema = Path("04_Core/storage/schema_v0.2.sql")
            created.store.initialize_schema(schema, expected_version="0.2")
        finally:
            created.close()

        approved = existing_capability(target, volume)
        store = factory.open_existing_store(approved, timeout=2.5)
        try:
            assert store.connection.busy_timeout_ms == 2500
            assert store.connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert store.connection.execute(
                "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
            ).fetchone()[0] == "0.2"
            assert target.is_file()
        finally:
            store.connection.close()
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows OPEN_EXISTING semantics only")
def test_factory_existing_database_integrity_and_schema_are_checked_without_fixed_hash():
    target = Path(gettempdir()) / f"storage-open-existing-valid-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(target.parent))
    resources = factory.create_new_resources(capability(target, volume))
    try:
        resources.store.initialize_schema(
            Path("04_Core/storage/schema_v0.2.sql"),
            expected_version="0.2",
        )
    finally:
        resources.close()
    approved = existing_capability(target, volume)
    try:
        store = factory.open_existing_store(approved)
        try:
            assert store.connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert store.connection.execute(
                "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
            ).fetchone()[0] == "0.2"
        finally:
            store.connection.close()
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows OPEN_EXISTING semantics only")
def test_factory_rejects_existing_database_with_wrong_schema_without_fixed_hash():
    target = Path(gettempdir()) / f"storage-open-existing-wrong-schema-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(target.parent))
    resources = factory.create_new_resources(capability(target, volume))
    resources.close()
    import apsw
    connection = apsw.Connection(str(target))
    try:
        connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.1')")
    finally:
        connection.close()
    approved = existing_capability(target, volume)
    try:
        with pytest.raises(StorageError, match="schema version"):
            factory.open_existing_store(approved)
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows OPEN_EXISTING semantics only")
def test_factory_existing_database_never_creates_a_missing_target():
    target = Path(gettempdir()) / f"storage-open-existing-missing-{uuid4().hex}.sqlite3"
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(target.parent))
    approved = existing_capability(target, volume, "0" * 64)
    with pytest.raises(StorageError, match="must exist"):
        factory.open_existing_store(approved)
    assert not target.exists()
