from __future__ import annotations

import json
from pathlib import Path
import pytest

from ai_kiwoom_gateway.storage.db_path import CANONICAL_DB_RELATIVE_PATH, resolve_repo_relative_db_path


def _runner():
    from importlib.util import spec_from_file_location, module_from_spec
    root = Path(__file__).resolve().parents[3]
    file = root / "09_Validation" / "tools" / "run_consumer_api.py"
    spec = spec_from_file_location("gateway_n2e_runner_test", file)
    module = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _manifest(tmp_path: Path, **overrides):
    data = {
        "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "payload_content_readback": False,
        "database_identity": {
            "database_name": "main",
            "database_path": str(tmp_path / "raw.sqlite3"),
            "identity_method": "WINDOWS_VOLUME_SERIAL_FILE_INDEX",
            "volume_serial": "00000001",
            "file_index": "0000000000000002",
            "identity_key": "00000001:0000000000000002",
        },
    }
    data.update(overrides)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path, data


def test_manifest_loader_accepts_consistent_read_only_identity(tmp_path: Path):
    runner = _runner()
    path, data = _manifest(tmp_path)
    assert runner._load_expected_database_identity(
        path, expected_database_path=data["database_identity"]["database_path"]
    ) == data["database_identity"]


@pytest.mark.parametrize("field,value", [
    ("environment", "DEMO"), ("read_only", False),
    ("execution_enabled", True), ("payload_content_readback", True),
    ("status", "MARKET_SNAPSHOT_RAW_PERSISTENCE_INCOMPLETE"),
])
def test_manifest_loader_rejects_unsafe_invariants(tmp_path: Path, field, value):
    runner = _runner()
    path, _ = _manifest(tmp_path, **{field: value})
    with pytest.raises(SystemExit):
        runner._load_expected_database_identity(path)


def test_manifest_loader_rejects_wrong_database_path(tmp_path: Path):
    runner = _runner()
    path, _ = _manifest(tmp_path)
    with pytest.raises(SystemExit, match="canonical Consumer database path"):
        runner._load_expected_database_identity(path, expected_database_path=tmp_path / "other.sqlite3")


def test_manifest_loader_rejects_identity_key_inconsistency(tmp_path: Path):
    runner = _runner()
    path, data = _manifest(tmp_path)
    data["database_identity"]["identity_key"] = "00000001:0000000000000003"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="inconsistent"):
        runner._load_expected_database_identity(path)


def test_db_path_resolver_only_accepts_approved_canonical_path():
    root = Path.cwd() / "synthetic" / "repository"
    assert resolve_repo_relative_db_path(root, CANONICAL_DB_RELATIVE_PATH) == (
        Path(root) / CANONICAL_DB_RELATIVE_PATH
    )
