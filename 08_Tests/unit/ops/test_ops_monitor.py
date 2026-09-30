from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OPS = ROOT / "10_Ops"
CONFIG = OPS / "config" / "ops_config_v0.1.json"
SCRIPTS = OPS / "scripts"


def _config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))


def test_monitor_is_observation_only_by_default() -> None:
    monitor = _config()["monitor"]
    assert monitor["enabled"] is True
    assert monitor["auto_recovery_enabled"] is False
    assert monitor["realtime_age_alerts_enabled"] is False
    assert monitor["sample_interval_sec"] >= 1
    assert monitor["threshold_status"] == "PROVISIONAL_UNTIL_SHADOW_RUNTIME"


def test_batch2_monitor_scripts_exist() -> None:
    expected = {
        "Monitor.Common.ps1",
        "monitor_gateway.ps1",
        "watch_gateway.ps1",
        "summarize_ops_day.ps1",
    }
    assert expected.issubset({p.name for p in SCRIPTS.glob("*.ps1")})


def test_monitor_covers_required_health_signals() -> None:
    source = (SCRIPTS / "monitor_gateway.ps1").read_text(encoding="utf-8-sig")
    for token in (
        "process_down_detected",
        "endpoint_failure_detected",
        "openapi_disconnect_detected",
        "realtime_age_state",
        "cpu_percent",
        "runtime_data",
        "disk",
    ):
        assert token in source


def test_core_runtime_counters_are_authoritatively_wired() -> None:
    monitor = (SCRIPTS / "monitor_gateway.ps1").read_text(encoding="utf-8-sig")
    common = (SCRIPTS / "Monitor.Common.ps1").read_text(encoding="utf-8-sig")
    ops_common = (SCRIPTS / "Ops.Common.ps1").read_text(encoding="utf-8-sig")

    assert "runtime_instrumentation = $coreRuntimeMetrics" in monitor
    assert "retry_policy = \"NONE_V0_1\"" in common
    assert "retry_count = $restRetry" in common
    assert "sqlite_write_failure_count" not in monitor
    assert "AI_KIWOOM_OPS_RUNTIME_METRICS_DIR" in ops_common
    assert "provider_logical_rest_error_count = $null" in monitor


def test_status_skips_endpoint_timeouts_when_process_is_not_running() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert 'Error="PROCESS_NOT_RUNNING"' in source
    assert 'if ($adapterProcess.State -eq "RUNNING")' in source
    assert 'if ($consumerProcess.State -eq "RUNNING")' in source


def test_json_status_preserves_nonzero_degraded_exit_code() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert 'if ($Json) {' in source
    assert '$report | ConvertTo-Json -Depth 8' in source
    assert 'if ($overall -in @("DEGRADED", "SERVER_MISMATCH_DEMO")) { exit 1 }' in source
    assert '$report | ConvertTo-Json -Depth 8\n    exit 0' not in source


def test_watchdog_has_no_auto_recovery_action() -> None:
    source = (SCRIPTS / "watch_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "auto_recovery_enabled" in source
    assert "Stop-Process" not in source
    assert "start_gateway.ps1" not in source


def test_daily_summary_tracks_health_and_resource_growth() -> None:
    source = (SCRIPTS / "summarize_ops_day.ps1").read_text(encoding="utf-8-sig")
    for token in (
        "process_down_samples",
        "endpoint_failure_samples",
        "disconnect_samples",
        "runtime_data",
        "growth_bytes",
        "adapter_cpu_percent_max",
        "consumer_cpu_percent_max",
        "rest_failure_delta",
        "rest_retry_delta",
        "rest_backoff_delta",
        "sqlite_write_failure_delta",
        "storage_pipeline_failure_delta",
    ):
        assert token in source


def test_monitor_aggregates_metrics_persistence_health() -> None:
    source = (SCRIPTS / "Monitor.Common.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "metrics_persistence" in source
    assert "snapshot_failure_count" in source
    assert "replace_retry_count" in source
    assert "OPS_RUNTIME_SNAPSHOT_ONLY" in source
