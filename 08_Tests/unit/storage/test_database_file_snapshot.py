import os
from pathlib import Path

import pytest

from ai_kiwoom_gateway.storage.database_file_snapshot import (
    DatabaseFileSnapshotError,
    capture_database_file_bundle,
    locked_database_file_bundle,
)


pytestmark = pytest.mark.skipif(
    os.name != "nt",
    reason="stable DB file-bundle snapshots use Win32 file handles",
)


def test_capture_database_hash_with_explicit_null_sidecars(tmp_path):
    database = tmp_path / "synthetic.sqlite3"
    database.write_bytes(b"synthetic-main-db-bytes")

    snapshot = capture_database_file_bundle(database)

    assert snapshot.database.present is True
    assert snapshot.database.sha256 is not None
    assert snapshot.database.size == len(b"synthetic-main-db-bytes")
    assert snapshot.database.volume_serial is not None
    assert snapshot.database.file_index is not None
    assert snapshot.wal.present is False
    assert snapshot.wal.sha256 is None
    assert snapshot.shm.present is False
    assert snapshot.shm.sha256 is None
    assert snapshot.to_manifest_hashes() == {
        "database_sha256": snapshot.database.sha256,
        "database_wal_sha256": None,
        "database_shm_sha256": None,
    }


def test_capture_hashes_all_present_bundle_members(tmp_path):
    database = tmp_path / "synthetic.sqlite3"
    wal = Path(str(database) + "-wal")
    shm = Path(str(database) + "-shm")
    database.write_bytes(b"main")
    wal.write_bytes(b"wal")
    shm.write_bytes(b"shm")

    snapshot = capture_database_file_bundle(database)

    import hashlib

    assert snapshot.database.sha256 == hashlib.sha256(b"main").hexdigest()
    assert snapshot.wal.sha256 == hashlib.sha256(b"wal").hexdigest()
    assert snapshot.shm.sha256 == hashlib.sha256(b"shm").hexdigest()
    assert snapshot.wal.present is True
    assert snapshot.shm.present is True


def test_exclusive_bundle_lock_blocks_second_open_and_releases_afterward(tmp_path):
    database = tmp_path / "exclusive.sqlite3"
    database.write_bytes(b"main")

    with locked_database_file_bundle(database) as snapshot:
        assert snapshot.database.present is True
        with pytest.raises(OSError):
            database.open("rb")

    with database.open("rb") as stream:
        assert stream.read() == b"main"
    assert capture_database_file_bundle(database) == snapshot


def test_existing_open_handle_makes_snapshot_fail_closed(tmp_path):
    database = tmp_path / "already-open.sqlite3"
    database.write_bytes(b"main")

    with database.open("rb"):
        with pytest.raises(DatabaseFileSnapshotError, match="open by another process"):
            capture_database_file_bundle(database)


def test_sidecar_appearance_during_lock_is_rejected(tmp_path):
    database = tmp_path / "sidecar-race.sqlite3"
    database.write_bytes(b"main")
    wal = Path(str(database) + "-wal")

    with pytest.raises(DatabaseFileSnapshotError, match="WAL appeared or disappeared"):
        with locked_database_file_bundle(database):
            wal.write_bytes(b"late wal")


def test_existing_sidecar_cannot_be_modified_while_locked(tmp_path):
    database = tmp_path / "locked-sidecar.sqlite3"
    wal = Path(str(database) + "-wal")
    database.write_bytes(b"main")
    wal.write_bytes(b"wal")

    with locked_database_file_bundle(database) as snapshot:
        assert snapshot.wal.sha256 is not None
        with pytest.raises(OSError):
            wal.write_bytes(b"changed")

    assert capture_database_file_bundle(database) == snapshot


def test_snapshot_handles_are_released_after_caller_exception(tmp_path):
    database = tmp_path / "exception-cleanup.sqlite3"
    database.write_bytes(b"main")

    with pytest.raises(RuntimeError, match="synthetic interruption"):
        with locked_database_file_bundle(database):
            raise RuntimeError("synthetic interruption")

    assert capture_database_file_bundle(database).database.present is True


def test_reparse_point_database_is_rejected_when_symlink_creation_is_available(tmp_path):
    target = tmp_path / "target.sqlite3"
    link = tmp_path / "link.sqlite3"
    target.write_bytes(b"main")
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Windows symlink creation is not available to this test account")

    with pytest.raises(DatabaseFileSnapshotError, match="regular file"):
        capture_database_file_bundle(link)


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite sharing semantics only")
def test_stable_snapshot_releases_lock_for_existing_sqlite_store_factory(tmp_path):
    import apsw

    from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
        WindowsExclusiveAPSWDatabaseFactory,
    )
    from ai_kiwoom_gateway.runtime.storage_path_policy import (
        StorageTargetState,
        StorageTargetPaths,
    )
    from ai_kiwoom_gateway.runtime.openapi_futures_config import (
        ExistingDatabaseOpenEvidence,
        AuthorizedStoreFactoryCapability,
        authorize_existing_storage_open,
    )

    database = tmp_path / "writer-handoff.sqlite3"
    connection = apsw.Connection(str(database))
    try:
        connection.execute(
            "CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO schema_meta VALUES('storage_schema_version','0.2')"
        )
    finally:
        connection.close()

    # The exclusive snapshot must release every file handle on return, so the
    # existing Store Factory's read/write open can proceed afterward.
    bundle = capture_database_file_bundle(database)
    assert bundle.database.present is True
    factory = WindowsExclusiveAPSWDatabaseFactory()
    volume = factory._inspector.volume_identity(str(tmp_path))
    approved = ApprovedExistingDatabaseTarget(
        canonical_path=str(database),
        approved_volume_identity=volume,
        environment="SYNTHETIC",
        database_open_authorization_id="SYNTHETIC-ONLY",
        schema_version="0.2",
    )
    store = factory.open_existing_store(approved)
    try:
        assert store.connection.execute(
            "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
        ).fetchone()[0] == "0.2"
    finally:
        store.connection.close()
