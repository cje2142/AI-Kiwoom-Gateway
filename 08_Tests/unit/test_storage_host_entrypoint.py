from __future__ import annotations

import json
from pathlib import Path

from ai_kiwoom_gateway.runtime import storage_host_entrypoint as entrypoint

REPO_ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = REPO_ROOT / "10_Ops" / "config" / "storage_ingestion_host_v0.1.json"


def _fixture(tmp_path: Path):
    policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    root = tmp_path / "runtime"
    db = root / policy["database_relative_path"]
    realtime = root / policy["realtime_root_relative_path"]
    db.parent.mkdir(parents=True)
    db.write_bytes(b"sentinel-not-a-real-sqlite-database")
    realtime.mkdir(parents=True)
    config = tmp_path / "policy.json"
    config.write_text(json.dumps(policy), encoding="utf-8")
    return config, root


def _run(capsys, config: Path, root: Path, dry_run: bool = True):
    argv = ["--config", str(config), "--runtime-root", str(root)]
    if dry_run:
        argv.append("--dry-run")
    code = entrypoint.main(argv)
    return code, json.loads(capsys.readouterr().out)


def test_dry_run_ready_reports_disabled_and_no_activation(tmp_path, capsys, monkeypatch):
    config, root = _fixture(tmp_path)
    db = root / "runtime_data" / "storage_ingestion" / "storage_raw.sqlite3"
    before = db.read_bytes()

    def forbidden(*args, **kwargs):
        raise AssertionError("SQLite connection must not be opened")

    monkeypatch.setattr("sqlite3.connect", forbidden)
    code, payload = _run(capsys, config, root)

    assert code == entrypoint.EXIT_OK
    assert payload["verdict"] == "PREFLIGHT_READY_DISABLED"
    assert payload["enabled"] is False
    assert payload["activation_authorized"] is False
    assert payload["dry_run"] is True
    assert payload["runtime_constructed"] is False
    assert payload["database_opened"] is False
    assert payload["network_start_performed"] is False
    assert db.read_bytes() == before


def test_missing_dry_run_flag_fails_closed(tmp_path, capsys):
    config, root = _fixture(tmp_path)
    code, payload = _run(capsys, config, root, dry_run=False)
    assert code == entrypoint.EXIT_USAGE
    assert payload["verdict"] == "BLOCKED"
    assert payload["reason_codes"] == ["DRY_RUN_FLAG_REQUIRED"]


def test_invalid_json_returns_structured_blocked_result(tmp_path, capsys):
    root = tmp_path / "runtime"
    root.mkdir()
    config = tmp_path / "invalid.json"
    config.write_text("{invalid", encoding="utf-8")
    code, payload = _run(capsys, config, root)
    assert code == entrypoint.EXIT_BLOCKED
    assert payload["verdict"] == "BLOCKED"
    assert payload["reason_codes"] == ["STORAGE_PREFLIGHT_INPUT_INVALID"]
    assert payload["runtime_constructed"] is False


def test_missing_db_is_blocked_and_not_created(tmp_path, capsys):
    policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    root = tmp_path / "runtime"
    (root / policy["realtime_root_relative_path"]).mkdir(parents=True)
    config = tmp_path / "policy.json"
    config.write_text(json.dumps(policy), encoding="utf-8")
    db = root / policy["database_relative_path"]
    code, payload = _run(capsys, config, root)
    assert code == entrypoint.EXIT_BLOCKED
    assert payload["verdict"] == "BLOCKED"
    assert "STORAGE_DB_TARGET_NOT_PRESENT" in payload["reason_codes"]
    assert not db.exists()


def test_activation_true_is_blocked(tmp_path, capsys):
    policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    policy["enabled"] = True
    root = tmp_path / "runtime"
    db = root / policy["database_relative_path"]
    db.parent.mkdir(parents=True)
    db.write_bytes(b"sentinel")
    (root / policy["realtime_root_relative_path"]).mkdir(parents=True)
    config = tmp_path / "policy.json"
    config.write_text(json.dumps(policy), encoding="utf-8")
    code, payload = _run(capsys, config, root)
    assert code == entrypoint.EXIT_BLOCKED
    assert "STORAGE_ACTIVATION_FLAGS_MUST_REMAIN_DISABLED" in payload["reason_codes"]


def test_preflight_exception_fails_closed(tmp_path, capsys, monkeypatch):
    config, root = _fixture(tmp_path)

    def fail(*args, **kwargs):
        raise OSError("synthetic failure")

    monkeypatch.setattr(entrypoint, "preflight_storage_host", fail)
    code, payload = _run(capsys, config, root)
    assert code == entrypoint.EXIT_BLOCKED
    assert payload["reason_codes"] == ["STORAGE_PREFLIGHT_INPUT_INVALID"]
    assert payload["database_opened"] is False
