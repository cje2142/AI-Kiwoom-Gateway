from __future__ import annotations

import os

import apsw
import pytest

from ai_kiwoom_gateway.storage.sqlite_identity import (
    same_sqlite_file_identity,
    sqlite_main_file_identity,
)


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite VFS handle API")
def test_two_open_connections_to_same_database_have_same_physical_identity(tmp_path) -> None:
    db = tmp_path / "shared.sqlite3"
    first = apsw.Connection(str(db))
    second = apsw.Connection(str(db))
    try:
        left = sqlite_main_file_identity(first)
        right = sqlite_main_file_identity(second)
        assert left["database_name"] == "main"
        assert left["database_path"] == right["database_path"]
        assert left["identity_method"] == "WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX"
        assert same_sqlite_file_identity(left, right)
    finally:
        first.close()
        second.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite VFS handle API")
def test_different_database_files_have_different_physical_identity(tmp_path) -> None:
    first = apsw.Connection(str(tmp_path / "first.sqlite3"))
    second = apsw.Connection(str(tmp_path / "second.sqlite3"))
    try:
        assert not same_sqlite_file_identity(
            sqlite_main_file_identity(first), sqlite_main_file_identity(second)
        )
    finally:
        first.close()
        second.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite VFS handle API")
def test_hardlinks_have_same_open_handle_identity(tmp_path) -> None:
    original_path = tmp_path / "original.sqlite3"
    original = apsw.Connection(str(original_path))
    try:
        original.execute("CREATE TABLE sample (value INTEGER)")
        hardlink_path = tmp_path / "hardlink.sqlite3"
        os.link(original_path, hardlink_path)
        hardlink = apsw.Connection(str(hardlink_path))
        try:
            assert same_sqlite_file_identity(
                sqlite_main_file_identity(original),
                sqlite_main_file_identity(hardlink),
            )
        finally:
            hardlink.close()
    finally:
        original.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite VFS handle API")
def test_path_replacement_does_not_confuse_existing_handle_and_reconnect(tmp_path) -> None:
    path = tmp_path / "database.sqlite3"
    replacement = tmp_path / "replacement.sqlite3"
    original = apsw.Connection(str(path))
    replacement_conn = apsw.Connection(str(replacement))
    original.execute("CREATE TABLE sample (value INTEGER)")
    replacement_conn.execute("CREATE TABLE sample (value INTEGER)")
    old_identity = sqlite_main_file_identity(original)
    replacement_conn.close()
    moved = tmp_path / "old.sqlite3"
    original.close()
    os.replace(path, moved)
    os.replace(replacement, path)
    reconnected = apsw.Connection(str(path))
    try:
        assert not same_sqlite_file_identity(old_identity, sqlite_main_file_identity(reconnected))
    finally:
        reconnected.close()


@pytest.mark.skipif(os.name == "nt", reason="POSIX fail-closed behavior")
def test_posix_handle_identity_fails_closed(tmp_path) -> None:
    connection = apsw.Connection(str(tmp_path / "posix.sqlite3"))
    try:
        with pytest.raises(NotImplementedError, match="unsupported on this platform"):
            sqlite_main_file_identity(connection)
    finally:
        connection.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows SQLite VFS handle API")
def test_memory_database_has_no_file_identity() -> None:
    connection = apsw.Connection(":memory:")
    try:
        with pytest.raises(ValueError, match="file-backed"):
            sqlite_main_file_identity(connection)
    finally:
        connection.close()
