from pathlib import Path

import pytest

from ai_kiwoom_gateway.storage.db_path import resolve_repo_relative_db_path


ROOT = "/synthetic/repository"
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


def _create_gateway_root(root: Path) -> None:
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "config").write_text(
        '[remote "origin"]\n\turl = https://github.com/cje2142/AI-Kiwoom-Gateway.git\n',
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "ai-kiwoom-gateway"\n',
        encoding="utf-8",
    )
    (root / "04_Core" / "storage").mkdir(parents=True)
    (root / "04_Core" / "storage" / "schema_v0.1.sql").write_text("-- schema\n", encoding="utf-8")
    (root / "PROJECT_INSTRUCTIONS.md").write_text("# Gateway\n", encoding="utf-8")


def test_resolves_shared_db_under_explicit_canonical_operational_root(tmp_path, monkeypatch):
    import ai_kiwoom_gateway.storage.db_path as db_path

    _create_gateway_root(tmp_path)
    monkeypatch.setattr(db_path, "CANONICAL_OPERATIONAL_DATA_ROOT", tmp_path)
    resolved = db_path.resolve_operational_db_path(
        "/synthetic/candidate-worktree",
        CANONICAL,
        str(tmp_path),
    )
    assert resolved == tmp_path / "runtime_data" / "market_capture" / "market_raw.sqlite3"


def test_rejects_operational_root_that_is_not_the_approved_canonical_path(tmp_path, monkeypatch):
    import ai_kiwoom_gateway.storage.db_path as db_path

    approved = tmp_path / "approved"
    alternate = tmp_path / "alternate"
    _create_gateway_root(approved)
    _create_gateway_root(alternate)
    monkeypatch.setattr(db_path, "CANONICAL_OPERATIONAL_DATA_ROOT", approved)
    with pytest.raises(ValueError, match="does not match the canonical"):
        db_path.resolve_operational_db_path("/synthetic/candidate", CANONICAL, alternate)


def test_rejects_operational_root_with_wrong_origin(tmp_path, monkeypatch):
    import ai_kiwoom_gateway.storage.db_path as db_path

    _create_gateway_root(tmp_path)
    (tmp_path / ".git" / "config").write_text(
        '[remote "origin"]\n\turl = https://github.com/example/other.git\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(db_path, "CANONICAL_OPERATIONAL_DATA_ROOT", tmp_path)
    with pytest.raises(ValueError, match="origin is not"):
        db_path.resolve_operational_data_root(tmp_path)
