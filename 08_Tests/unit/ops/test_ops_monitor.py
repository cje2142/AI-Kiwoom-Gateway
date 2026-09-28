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


def test_unexposed_runtime_counters_are_not_fabricated() -> None:
    source = (SCRIPTS / "monitor_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "rest_consecutive_error_count = $null" in source
    assert "rest_retry_count = $null" in source
    assert "rest_backoff_count = $null" in source
    assert "sqlite_write_failure_count = $null" in source
    assert 'reason = "NOT_EXPOSED_BY_CURRENT_RUNTIME"' in source


def test_status_skips_endpoint_timeouts_when_process_is_not_running() -> None:
    source = (SCRIPTS / "status_gateway.ps1").read_text(encoding="utf-8-sig")
    assert 'Error="PROCESS_NOT_RUNNING"' in source
    assert 'if ($adapterProcess.State -eq "RUNNING")' in source
    assert 'if ($consumerProcess.State -eq "RUNNING")' in source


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
    ):
        assert token in source
