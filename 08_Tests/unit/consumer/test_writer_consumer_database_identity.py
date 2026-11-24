from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from ai_kiwoom_gateway.storage.sqlite_identity import (
    same_sqlite_file_identity,
    sqlite_main_file_identity,
)
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _identity_store(path: Path) -> SQLiteStore:
    store = SQLiteStore.open(path)
    store.connection.execute("CREATE TABLE IF NOT EXISTS identity_test (value INTEGER)")
    store.connection.commit()
    return store


def test_writer_and_consumer_identity_match_same_physical_database(tmp_path: Path) -> None:
    path = tmp_path / "shared.sqlite3"
    writer = _identity_store(path)
    consumer = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        expected = writer.main_database_identity()
        observed = sqlite_main_file_identity(consumer)
        assert same_sqlite_file_identity(expected, observed)
        assert expected["identity_key"] == observed["identity_key"]
    finally:
        consumer.close()
        writer.close()


def test_writer_and_consumer_identity_mismatch_different_files(tmp_path: Path) -> None:
    writer = _identity_store(tmp_path / "writer.sqlite3")
    consumer = sqlite3.connect(tmp_path / "consumer.sqlite3")
    try:
        assert not same_sqlite_file_identity(
            writer.main_database_identity(),
            sqlite_main_file_identity(consumer),
        )
    finally:
        consumer.close()
        writer.close()


def test_symlink_alias_resolves_to_same_physical_file(tmp_path: Path) -> None:
    path = tmp_path / "primary.sqlite3"
    writer = _identity_store(path)
    alias = tmp_path / "alias.sqlite3"
    try:
        alias.symlink_to(path)
    except (OSError, NotImplementedError):
        writer.close()
        pytest.skip("symlink creation not available on this Windows account")
    consumer = sqlite3.connect(f"file:{alias.as_posix()}?mode=ro", uri=True)
    try:
        assert same_sqlite_file_identity(
            writer.main_database_identity(),
            sqlite_main_file_identity(consumer),
        )
    finally:
        consumer.close()
        writer.close()


def test_identity_sampling_detects_path_replacement_before_reopen(tmp_path: Path, monkeypatch) -> None:
    import ai_kiwoom_gateway.storage.sqlite_identity as identity_module

    original = tmp_path / "original.sqlite3"
    replacement = tmp_path / "replacement.sqlite3"
    writer = _identity_store(original)
    sqlite3.connect(replacement).close()
    original_link = tmp_path / "original-link.sqlite3"
    try:
        original_link.symlink_to(original)
    except (OSError, NotImplementedError):
        writer.close()
        pytest.skip("symlink creation not available on this Windows account")

    # SQLite connection stays open on the original file, while the path is
    # redirected to the replacement file before identity sampling.
    original_link.unlink()
    original_link.symlink_to(replacement)
    consumer = sqlite3.connect(f"file:{original_link.as_posix()}?mode=ro", uri=True)
    try:
        # sqlite_main_file_identity samples the path exposed by this connection,
        # so expected identity must represent the target actually resolved.
        # This test documents that the identity function does not prove SQLite's
        # internal OS handle identity under path substitution.
        sampled = sqlite_main_file_identity(consumer)
        assert sampled["database_path"] == str(replacement.resolve())
        assert sampled["identity_key"] != writer.main_database_identity()["identity_key"]
    finally:
        consumer.close()
        writer.close()
