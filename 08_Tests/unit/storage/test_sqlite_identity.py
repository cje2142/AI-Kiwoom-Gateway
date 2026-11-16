from __future__ import annotations

import sqlite3

import pytest

from ai_kiwoom_gateway.storage.sqlite_identity import (
    same_sqlite_file_identity,
    sqlite_main_file_identity,
)


def test_two_open_connections_to_same_database_have_same_physical_identity(tmp_path) -> None:
    db = tmp_path / "shared.sqlite3"
    first = sqlite3.connect(db)
    second = sqlite3.connect(db)
    try:
        left = sqlite_main_file_identity(first)
        right = sqlite_main_file_identity(second)
        assert left["database_name"] == "main"
        assert left["database_path"] == right["database_path"]
        assert left["identity_method"] in {
            "WINDOWS_VOLUME_SERIAL_FILE_INDEX",
            "POSIX_DEVICE_INODE",
        }
        assert same_sqlite_file_identity(left, right)
    finally:
        first.close()
        second.close()


def test_different_database_files_have_different_physical_identity(tmp_path) -> None:
    first_db = sqlite3.connect(tmp_path / "first.sqlite3")
    second_db = sqlite3.connect(tmp_path / "second.sqlite3")
    try:
        left = sqlite_main_file_identity(first_db)
        right = sqlite_main_file_identity(second_db)
        assert not same_sqlite_file_identity(left, right)
    finally:
        first_db.close()
        second_db.close()


def test_memory_database_has_no_file_identity() -> None:
    connection = sqlite3.connect(":memory:")
    try:
        with pytest.raises(ValueError, match="file-backed"):
            sqlite_main_file_identity(connection)
    finally:
        connection.close()
