from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
    ApprovedNewDatabaseTarget,
    WindowsExclusiveDatabaseCreator,
    open_approved_existing_database,
)


def capability(path: Path) -> ApprovedNewDatabaseTarget:
    return ApprovedNewDatabaseTarget(
        canonical_path=str(path),
        approved_volume_identity="VOL-TEST",
        environment="VALIDATION",
        authorization_id="TEST-ONLY-APPROVAL",
    )


def test_capability_rejects_missing_or_invalid_fields(tmp_path):
    with pytest.raises(ValueError, match='required'):
        ApprovedNewDatabaseTarget(str(tmp_path / 'db.sqlite3'), '', 'VALIDATION', 'x')
    with pytest.raises(ValueError, match='explicit'):
        ApprovedNewDatabaseTarget(str(tmp_path / 'db.sqlite3'), 'VOL-TEST', '', 'x')


def test_existing_target_is_never_overwritten_or_truncated(tmp_path):
    target = tmp_path / 'storage_raw.sqlite3'
    target.write_bytes(b'preserve-this-file')
    creator = WindowsExclusiveDatabaseCreator.__new__(WindowsExclusiveDatabaseCreator)
    with pytest.raises(OSError):
        creator.reserve_new_file(capability(target))
    assert target.read_bytes() == b'preserve-this-file'


def test_existing_database_attachment_is_blocked_until_gate_a():
    with pytest.raises(StorageError, match='Gate A'):
        open_approved_existing_database('anything')


@pytest.mark.skipif(os.name != 'nt', reason='Windows CREATE_NEW semantics only')
def test_new_database_reservation_fails_closed_without_same_handle_bridge(tmp_path):
    creator = WindowsExclusiveDatabaseCreator()
    target = tmp_path / 'new.sqlite3'
    with pytest.raises(StorageError, match='UNSUPPORTED'):
        creator.reserve_new_file(capability(target))
    assert not target.exists()


@pytest.mark.skipif(os.name != 'nt', reason='Windows CREATE_NEW semantics only')
def test_create_new_race_loser_does_not_change_existing_file(tmp_path):
    target = tmp_path / 'already.sqlite3'
    target.write_bytes(b'unchanged')
    creator = WindowsExclusiveDatabaseCreator()
    with pytest.raises(FileExistsError):
        creator.reserve_new_file(capability(target))
    assert target.read_bytes() == b'unchanged'
