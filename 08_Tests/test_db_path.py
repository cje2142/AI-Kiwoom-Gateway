from pathlib import Path

import pytest

import ai_kiwoom_gateway.storage.db_path as db_path
from ai_kiwoom_gateway.storage.db_path import (
    resolve_operational_db_path,
    resolve_repo_relative_db_path,
)


# Use an absolute synthetic root on the host OS without creating it. The resolver
# is lexical for this helper and intentionally does not require filesystem access.
ROOT = str(Path.cwd() / "synthetic-repository")
CANONICAL = "runtime_data/market_capture/market_raw.sqlite3"


def _gateway_checkout_root(path: Path) -> Path:
    path.mkdir(parents=True)
    (path / ".git").mkdir()
    config = path / "10_Ops" / "config"
    config.mkdir(parents=True)
    (config / "ops_config_v0.1.json").write_text("{}", encoding="utf-8")
    gateway_config = path / "03_Config"
    gateway_config.mkdir(parents=True)
    (gateway_config / "gateway_config.example.json").write_text("{}", encoding="utf-8")
    return path


def test_resolves_canonical_path_from_repository_root_without_filesystem_access():
    result = resolve_repo_relative_db_path(ROOT, CANONICAL)
    assert result == Path(ROOT) / "runtime_data" / "market_capture" / "market_raw.sqlite3"


@pytest.mark.parametrize(
    "value",
    ["", "   ", "/tmp/raw.sqlite3", r"C:\\temp\\raw.sqlite3",
     "../outside.sqlite3", "runtime_data/../outside.sqlite3",
     "./runtime_data/raw.sqlite3", "runtime_data//raw.sqlite3", "other/db.sqlite3"],
)
def test_rejects_empty_rooted_and_noncanonical_paths(value):
    with pytest.raises(ValueError):
        resolve_repo_relative_db_path(ROOT, value)


def test_requires_absolute_repository_root():
    with pytest.raises(ValueError):
        resolve_repo_relative_db_path("relative/repository", CANONICAL)


def test_explicit_operational_root_wins_over_candidate_source_root(tmp_path, monkeypatch):
    candidate_root = _gateway_checkout_root(tmp_path / "candidate-worktree")
    operational_root = _gateway_checkout_root(tmp_path / "approved-gateway-checkout")
    monkeypatch.setattr(db_path, "APPROVED_OPERATIONAL_GATEWAY_ROOT", operational_root)

    resolved = resolve_operational_db_path(operational_root, CANONICAL)

    assert resolved == operational_root / "runtime_data" / "market_capture" / "market_raw.sqlite3"
    assert resolved != candidate_root / "runtime_data" / "market_capture" / "market_raw.sqlite3"


@pytest.mark.parametrize(
    "relative_path",
    ["", "/tmp/raw.sqlite3", r"C:\\temp\\raw.sqlite3",
     "../outside.sqlite3", "runtime_data/../outside.sqlite3", "other/db.sqlite3"],
)
def test_operational_root_still_rejects_noncanonical_database_paths(tmp_path, relative_path, monkeypatch):
    operational_root = _gateway_checkout_root(tmp_path / "approved-gateway-checkout")
    monkeypatch.setattr(db_path, "APPROVED_OPERATIONAL_GATEWAY_ROOT", operational_root)
    with pytest.raises(ValueError):
        resolve_operational_db_path(operational_root, relative_path)


def test_operational_root_must_match_approved_gateway_checkout_and_be_valid(tmp_path, monkeypatch):
    non_checkout = tmp_path / "not-a-checkout"
    non_checkout.mkdir()
    monkeypatch.setattr(db_path, "APPROVED_OPERATIONAL_GATEWAY_ROOT", non_checkout)

    with pytest.raises(ValueError, match="Gateway Git checkout"):
        resolve_operational_db_path(non_checkout, CANONICAL)

    with pytest.raises(ValueError, match="absolute"):
        resolve_operational_db_path("relative/root", CANONICAL)

    valid_root = _gateway_checkout_root(tmp_path / "valid-root")
    other_root = _gateway_checkout_root(tmp_path / "other-root")
    monkeypatch.setattr(db_path, "APPROVED_OPERATIONAL_GATEWAY_ROOT", valid_root)
    with pytest.raises(ValueError, match="approved canonical Gateway checkout"):
        resolve_operational_db_path(other_root, CANONICAL)
