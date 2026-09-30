from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OPS = ROOT / "10_Ops"
CONFIG = OPS / "config" / "ops_config_v0.1.json"
SCRIPTS = OPS / "scripts"


def _config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))


def test_ops_config_preserves_read_only_safety_boundary() -> None:
    config = _config()
    assert config["mode"] == "READ_ONLY"
    assert config["auto_start"] is False
    assert config["openapi_login"] == "MANUAL_INTERACTIVE"
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False
    assert config["adapter"]["bind_host"] in {"127.0.0.1", "localhost"}
    assert config["consumer"]["bind_host"] in {"127.0.0.1", "localhost"}
def test_ops_config_uses_separate_local_ports_and_seven_day_retention() -> None:
    config = _config()
    assert config["adapter"]["port"] == 18765
    assert config["consumer"]["port"] == 18766
    assert config["adapter"]["port"] != config["consumer"]["port"]
    assert config["runtime"]["retention_days"] == 7
    assert config["runtime"]["retention_apply_enabled"] is False


def test_batch1_scripts_cover_required_status_and_safety_checks() -> None:
    expected = {
        "start_gateway.ps1",
        "stop_gateway.ps1",
        "status_gateway.ps1",
        "cleanup_runtime_data.ps1",
        "Ops.Common.ps1",
    }
    assert expected.issubset({path.name for path in SCRIPTS.glob("*.ps1")})
    status = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    for token in ("ExecutionEnabled", "ServerType", "PRODUCTION", "RealtimeRegistered"):
        assert token in status
def test_retention_remains_dry_run_only_until_explicitly_enabled() -> None:
    cleanup = (SCRIPTS / "cleanup_runtime_data.ps1").read_text(encoding="utf-8-sig")
    assert "retention_apply_enabled" in cleanup
    assert "Retention deletion is disabled" in cleanup
    assert "Retention apply requires Gateway overall=STOPPED" in cleanup


def test_start_uses_existing_read_only_runtime_entrypoints() -> None:
    config = _config()
    adapter = ROOT / Path(config["adapter"]["exe_relative_path"])
    consumer = ROOT / Path(config["consumer"]["runner_relative_path"])
    assert adapter.exists()
    assert consumer.exists()
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "--login" in start
    assert "run_consumer_api.py" in config["consumer"]["runner_relative_path"]
