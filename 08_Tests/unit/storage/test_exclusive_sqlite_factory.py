from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
    ApprovedNewDatabaseTarget,
    WindowsExclusiveAPSWDatabaseFactory,
    open_approved_existing_database,
)


def capability(path: Path, volume: str = "VOL-TEST") -> ApprovedNewDatabaseTarget:
    return ApprovedNewDatabaseTarget(
        canonical_path=str(path),
        approved_volume_identity=volume,
        environment="VALIDATION",
        authorization_id="TEST-ONLY-APPROVAL",
    )


def test_capability_rejects_missing_or_invalid_fields(tmp_path):
    with pytest.raises(ValueError, match="required"):
        ApprovedNewDatabaseTarget(str(tmp_path / "db.sqlite3"), "", "VALIDATION", "x")
    with pytest.raises(ValueError, match="explicit"):
        ApprovedNewDatabaseTarget(str(tmp_path / "db.sqlite3"), "VOL-TEST", "", "x")


def test_existing_database_attachment_is_blocked_until_gate_a():
    with pytest.raises(StorageError, match="Gate A"):
        open_approved_existing_database("anything")


@pytest.mark.skipif(os.name != "nt", reason="Windows CREATE_NEW and file identity only")
def test_factory_creates_exclusive_store_and_returns_single_connection():
    target = Path(gettempdir()) / f"storage-factory-store-{uuid4().hex}.sqlite3"
    creator = WindowsExclusiveAPSWDatabaseFactory()
    inspector = creator._inspector
    approved = capability(target, inspector.volume_identity(str(target.parent)))

    resources = creator.create_new_resources(approved)
    store = resources.store
    try:
        store.connection.execute("CREATE TABLE factory_proof(value INTEGER NOT NULL)")
        store.connection.execute("INSERT INTO factory_proof(value) VALUES (19)")
        store.connection.commit()
        assert store.connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert store.connection.execute("SELECT value FROM factory_proof").fetchone()[0] == 19
        assert target.is_file()

        # A second factory call must not attach to or truncate an existing DB.
        with pytest.raises(FileExistsError):
            creator.create_new_resources(approved)
        assert store.connection.execute("SELECT value FROM factory_proof").fetchone()[0] == 19
    finally:
        resources.close()
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows volume identity validation only")
def test_factory_rejects_wrong_approved_volume_before_creating_file():
    target = Path(gettempdir()) / f"storage-factory-volume-{uuid4().hex}.sqlite3"
    creator = WindowsExclusiveDatabaseCreator()
    with pytest.raises(StorageError, match="volume"):
        creator.create_new_store(capability(target, "WRONG-VOLUME-ID"))
    assert not target.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows path validation only")
def test_factory_requires_existing_parent_and_does_not_create_directories():
    parent = Path(gettempdir()) / f"storage-factory-missing-parent-{uuid4().hex}"
    target = parent / "storage_raw.sqlite3"
    creator = WindowsExclusiveDatabaseCreator()
    approved = capability(target, creator._inspector.volume_identity(str(Path(gettempdir()))))
    with pytest.raises(StorageError, match="parent directory"):
        creator.create_new_store(approved)
    assert not parent.exists()
    assert not target.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows CREATE_NEW collision semantics only")
def test_factory_existing_target_is_never_overwritten_or_truncated():
    target = Path(gettempdir()) / f"storage-factory-existing-{uuid4().hex}.sqlite3"
    original = b"preserve-this-file"
    target.write_bytes(original)
    try:
        creator = WindowsExclusiveDatabaseCreator()
        approved = capability(target, creator._inspector.volume_identity(str(target.parent)))
        with pytest.raises(FileExistsError):
            creator.create_new_store(approved)
        assert target.read_bytes() == original
    finally:
        target.unlink(missing_ok=True)


@pytest.mark.skipif(os.name != "nt", reason="Windows reparse-point policy only")
def test_factory_rejects_reparse_parent_component(tmp_path):
    # A junction/symlink requires OS privileges or developer mode on some
    # Windows configurations; skip only when the host cannot create one.
    root = Path(gettempdir()) / f"storage-factory-link-root-{uuid4().hex}"
    real = root.with_name(root.name + "-real")
    root.mkdir()
    real.mkdir()
    link = root / "junction"
    try:
        try:
            link.symlink_to(real, target_is_directory=True)
        except OSError:
            pytest.skip("host policy does not permit directory symlink creation")
        target = link / "storage_raw.sqlite3"
        creator = WindowsExclusiveDatabaseCreator()
        approved = capability(target, creator._inspector.volume_identity(str(link)))
        with pytest.raises(StorageError, match="reparse-point"):
            creator.create_new_store(approved)
        assert not target.exists()
    finally:
        if link.is_symlink():
            link.unlink()
        root.rmdir()
        real.rmdir()
