from pathlib import Path

import pytest

from ai_kiwoom_gateway.storage.db_path import resolve_repo_relative_db_path


# Use a host-native absolute path so this lexical-only test runs on Windows and POSIX.
ROOT = str(Path.cwd() / "synthetic" / "repository")
CANONICAL = "runtime_data/market_capture/market_raw.sqlite3"


def test_resolves_canonical_path_without_filesystem_access():
    assert resolve_repo_relative_db_path(ROOT, CANONICAL) == (
        Path(ROOT) / "runtime_data" / "market_capture" / "market_raw.sqlite3"
    )


@pytest.mark.parametrize("value", [
    "", "   ", "/tmp/raw.sqlite3", r"C:\\temp\\raw.sqlite3",
    "../outside.sqlite3", "runtime_data/../outside.sqlite3",
    "./runtime_data/raw.sqlite3", "runtime_data//raw.sqlite3", "other/db.sqlite3",
])
def test_rejects_empty_rooted_traversal_and_noncanonical_paths(value):
    with pytest.raises(ValueError):
        resolve_repo_relative_db_path(ROOT, value)


def test_requires_absolute_repository_root():
    with pytest.raises(ValueError):
        resolve_repo_relative_db_path("relative/repository", CANONICAL)
