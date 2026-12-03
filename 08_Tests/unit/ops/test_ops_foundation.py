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


def test_start_uses_configured_read_only_runtime_entrypoints() -> None:
    config = _config()
    adapter_project = ROOT / "05_Adapters" / "kiwoom_openapi_windows" / "KiwoomOpenApiWindowsAdapter.csproj"
    adapter_relative_path = Path(config["adapter"]["exe_relative_path"])
    consumer = ROOT / Path(config["consumer"]["runner_relative_path"])

    # The EXE is a build artifact ignored by Git. Its existence is verified by
    # SafeOffline's isolated publish and structural self-test, not by this
    # source-tree unit test.
    assert adapter_project.exists()
    assert adapter_relative_path.as_posix().endswith(
        "05_Adapters/kiwoom_openapi_windows/bin/Release/net6.0-windows/win-x86/AI.Kiwoom.OpenApi.WindowsAdapter.exe"
    )
    assert consumer.exists()
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "--login" in start
    assert "run_consumer_api.py" in config["consumer"]["runner_relative_path"]


def test_storage_status_aggregation_is_separate_and_non_activating() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    for token in (
        "NOT_CONFIGURED",
        "DISABLED",
        "BLOCKED",
        "STORAGE_DISABLED",
        "STORAGE_ACTIVATION_NOT_AUTHORIZED",
        "STORAGE_CONFIG_INVALID",
        "STORAGE_ACTIVATION_PATH_NOT_IMPLEMENTED",
        "host_constructed = $false",
        "runtime_started = $false",
        "database_opened = $false",
    ):
        assert token in source
    assert "storage_host_entrypoint" not in source
    assert "Start-Process" not in source
    assert "StorageIngestionHost" not in source
    assert '$overall = "READY"' in source


def test_storage_status_does_not_change_existing_gateway_overall_or_exit_contract() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert '$overall = "READY"' in source
    assert 'if ($overall -eq "SAFETY_BLOCK") { exit 2 }' in source
    assert 'if ($overall -in @("DEGRADED", "SERVER_MISMATCH_DEMO")) { exit 1 }' in source
    ready_branch = source.split('elseif ($connected -and $production -and $realtime -and $consumerReady) {', 1)[1].split('}', 1)[0]
    assert '$overall = "READY"' in ready_branch


def test_storage_status_validates_policy_types_and_unknown_fields_fail_closed() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert '$storagePolicy.version -is [string]' in source
    assert '$storagePolicy.enabled -is [bool]' in source
    assert '$storagePolicy.activation_authorized -is [bool]' in source
    assert '$unknownStorageKeys.Count -gt 0' in source
    assert '$missingStorageKeys.Count -gt 0' in source
    assert '$storageState = "BLOCKED"' in source


def test_storage_status_true_gates_remain_blocked_without_activation_path() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert '$storagePolicy.enabled -eq $false' not in source
    assert 'STORAGE_ACTIVATION_PATH_NOT_IMPLEMENTED' in source
    assert 'Start-Process' not in source
    assert 'storage_host_entrypoint' not in source
