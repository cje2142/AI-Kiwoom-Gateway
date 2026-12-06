from __future__ import annotations

import asyncio
import os
from pathlib import Path
from uuid import uuid4

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
    ApprovedNewDatabaseTarget,
    WindowsExclusiveAPSWDatabaseFactory,
)


pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows exclusive APSW factory only")


def test_factory_returns_store_and_allocator_on_same_verified_connection(tmp_path):
    factory = WindowsExclusiveAPSWDatabaseFactory()
    target_path = tmp_path / f"apsw-storage-{uuid4().hex}.sqlite3"
    target = ApprovedNewDatabaseTarget(
        canonical_path=str(target_path),
        approved_volume_identity=factory._inspector.volume_identity(str(tmp_path)),
        environment="SYNTHETIC",
        authorization_id="SYNTHETIC-TEST",
    )

    resources = factory.create_new_resources(target, timeout=2.5, range_size=3)
    try:
        assert resources.store.connection is resources.connection
        assert resources.allocator._connection is resources.connection
        assert resources.store.connection is resources.allocator._connection
        assert resources.connection._raw.get_busy_timeout() == 2500

        schema = Path("04_Core/storage/schema_v0.2.sql")
        resources.store.initialize_schema(schema, expected_version="0.2")
        assert asyncio.run(resources.allocator.next_sequence()) == 1
        assert asyncio.run(resources.allocator.next_sequence()) == 2
        assert not resources.connection.in_transaction
        assert resources.connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert target_path.is_file()
    finally:
        resources.close()
        target_path.unlink(missing_ok=True)


def test_factory_refuses_preexisting_file_without_modifying_bytes(tmp_path):
    factory = WindowsExclusiveAPSWDatabaseFactory()
    target_path = tmp_path / f"apsw-existing-{uuid4().hex}.sqlite3"
    original = b"must-not-be-truncated"
    target_path.write_bytes(original)
    target = ApprovedNewDatabaseTarget(
        canonical_path=str(target_path),
        approved_volume_identity=factory._inspector.volume_identity(str(tmp_path)),
        environment="SYNTHETIC",
        authorization_id="SYNTHETIC-TEST",
    )
    try:
        with pytest.raises(FileExistsError):
            factory.create_new_resources(target)
        assert target_path.read_bytes() == original
    finally:
        target_path.unlink(missing_ok=True)


def test_factory_existing_database_attach_api_fails_closed():
    from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import open_approved_existing_database

    with pytest.raises(StorageError, match="Gate A"):
        open_approved_existing_database("existing.sqlite3")
