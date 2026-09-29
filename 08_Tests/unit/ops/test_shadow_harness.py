from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OPS = ROOT / "10_Ops"
CONFIG = OPS / "config" / "ops_config_v0.1.json"
SCRIPTS = OPS / "scripts"


def _config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))


def test_shadow_config_is_conservative() -> None:
    shadow = _config()["shadow"]
    assert shadow["enabled"] is True
    assert shadow["default_duration_sec"] == 1800
    assert shadow["sample_interval_sec"] == 15
    assert shadow["require_production_ready"] is True
    assert shadow["automatic_recovery_enabled"] is False
    assert shadow["store_raw_market_events"] is False
def test_shadow_scripts_exist() -> None:
    expected = {
        "Shadow.Common.ps1",
        "run_shadow_observation.ps1",
        "summarize_shadow_run.ps1",
    }
    names = {p.name for p in SCRIPTS.glob("*.ps1")}
    assert expected.issubset(names)


def test_production_shadow_has_hard_ready_gate() -> None:
    source = (SCRIPTS / "run_shadow_observation.ps1").read_text(
        encoding="utf-8-sig"
    )
    for token in (
        'status.overall -ne "READY"',
        'status.adapter.connected -ne $true',
        'status.adapter.server_type -ne "PRODUCTION"',
        'status.adapter.realtime_registered -ne $true',
    ):
        assert token in source
    assert "start_gateway.ps1" not in source
    assert "stop_gateway.ps1" not in source
def test_shadow_harness_forbids_auto_recovery_and_raw_event_persistence() -> None:
    source = (SCRIPTS / "run_shadow_observation.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "shadow.automatic_recovery_enabled -ne $false" in source
    assert "shadow.store_raw_market_events -ne $false" in source
    assert "automatic_recovery_attempted = $false" in source


def test_shadow_summary_marks_incomplete_runs_for_review() -> None:
    source = (SCRIPTS / "summarize_shadow_run.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert 'RUN_NOT_COMPLETED' in source
    assert 'INCOMPLETE_OR_ABNORMAL' in source
    assert 'REVIEW_REQUIRED' in source
    assert 'exit 1' in source


def test_shadow_summary_has_required_operational_evidence() -> None:
    source = (SCRIPTS / "summarize_shadow_run.ps1").read_text(
        encoding="utf-8-sig"
    )
    for token in (
        "process_down_samples",
        "endpoint_failure_samples",
        "disconnect_samples",
        "event_count",
        "quality_observations",
        "rest_failure",
        "rest_retry",
        "rest_backoff",
        "sqlite_write_failure",
        "storage_pipeline_failure",
        "adapter_cpu_percent_max",
        "consumer_cpu_percent_max",
        "runtime_data_growth_bytes",
        "sqlite_growth_bytes",
        "recovery_action_count",
        "execution_safe_all_samples",
    ):
        assert token in source


def test_monitor_exposes_front_future_for_shadow_quality_probe() -> None:
    source = (SCRIPTS / "monitor_gateway.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "front_future_code = $status.adapter.front_future_code" in source
    assert "front_future_name = $status.adapter.front_future_name" in source


def test_shadow_summary_tracks_metrics_persistence_health() -> None:
    source = (SCRIPTS / "summarize_shadow_run.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "METRICS_PERSISTENCE_FAILURE_INCREMENT" in source
    assert "metrics_persistence_failure" in source
    assert "metrics_persistence_retry" in source
