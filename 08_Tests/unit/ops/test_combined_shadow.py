from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OPS = ROOT / "10_Ops"
CONFIG = OPS / "config" / "ops_config_v0.1.json"
SCRIPTS = OPS / "scripts"


def _config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))


def test_rest_shadow_config_is_conservative() -> None:
    cfg = _config()["rest_shadow"]
    assert cfg["enabled"] is True
    assert cfg["probe_interval_sec"] == 600
    assert cfg["expected_read_only_market_requests_per_probe"] == 6
    assert cfg["credential_input"] == "SECURE_INTERACTIVE_PROCESS_ONLY"
    assert cfg["persist_credentials"] is False
    assert cfg["capture_tool"].endswith(
        "capture_market_snapshot_production_readonly.py"
    )


def test_rest_shadow_runner_uses_repo_working_directory() -> None:
    source = (SCRIPTS / "run_rest_shadow_series.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "Start-Process -FilePath $python" in source
    assert "-WorkingDirectory $repo" in source
    assert "--ack-read-only-production" in source
    assert "capture_market_snapshot_production_readonly.py" not in source
    assert "config.rest_shadow.capture_tool" in source


def test_combined_launcher_uses_masked_interactive_credentials() -> None:
    source = (SCRIPTS / "run_combined_production_shadow.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert 'Read-Host "KIWOOM APP KEY" -AsSecureString' in source
    assert 'Read-Host "KIWOOM APP SECRET" -AsSecureString' in source
    assert "$env:KIWOOM_APP_KEY = $plainKey" in source
    assert "$env:KIWOOM_APP_SECRET = $plainSecret" in source
    assert "$env:KIWOOM_APP_KEY = $null" in source
    assert "$env:KIWOOM_APP_SECRET = $null" in source
    assert "credential_values_logged = $false" in source
    assert "credential_values_persisted_by_launcher = $false" in source


def test_combined_launcher_preserves_manual_gateway_boundary() -> None:
    source = (SCRIPTS / "run_combined_production_shadow.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert 'status.overall -ne "READY"' in source
    assert 'status.adapter.server_type -ne "PRODUCTION"' in source
    assert "start_gateway.ps1" not in source
    assert "stop_gateway.ps1" not in source
    assert "run_rest_shadow_series.ps1" in source
    assert "run_shadow_observation.ps1" in source

def test_combined_verdict_uses_rest_summary_as_authority() -> None:
    source = (SCRIPTS / "run_combined_production_shadow.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert "$restProcess.Refresh()" in source
    assert "rest_series_exit_code_authoritative = $false" in source
    assert "rest_series_summary_authoritative = $true" in source
    assert "failed_probe_count -eq 0" in source
    assert "passed_probe_count -eq [int]$restSummary.probe_count" in source
    assert 'restSummary.verdict -eq "PASS" -and $restExit -eq 0' not in source

def test_combined_launcher_accepts_inherited_process_credentials() -> None:
    source = (SCRIPTS / "run_combined_production_shadow.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert 'credentialSource = "INHERITED_PROCESS_ENVIRONMENT"' in source
    assert 'credentialSource = "SECURE_INTERACTIVE_PROCESS_ONLY"' in source
    assert "credential_source = $credentialSource" in source


def test_30min_then_close_chain_is_fail_closed() -> None:
    source = (SCRIPTS / "run_30min_then_close.ps1").read_text(
        encoding="utf-8-sig"
    )
    assert '[string]$CloseTime = "15:45"' in source
    assert 'FIRST_30MIN_NOT_PASS' in source
    assert 'First gate PASS. Starting long run' in source
    assert 'CLOSE_RUN_COMPLETED' in source
    assert 'credential_values_logged = $false' in source
    assert 'credential_values_persisted = $false' in source
    assert '$env:KIWOOM_APP_KEY = $null' in source
    assert '$env:KIWOOM_APP_SECRET = $null' in source
