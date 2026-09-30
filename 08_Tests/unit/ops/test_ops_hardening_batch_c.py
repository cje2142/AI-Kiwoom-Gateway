from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"


def _read(name: str) -> str:
    return (SCRIPTS / name).read_text(encoding="utf-8-sig")


def test_security_audit_never_emits_secret_values() -> None:
    source = _read("audit_security.ps1")
    assert "values_emitted = $false" in source
    assert "Secret values emitted       : false" in source
    assert "environment_presence" in source
    assert "runtime_data_tracked_file_count" in source
    assert "runtime_data_gitignored" in source
    assert "env_files_gitignored" in source
    assert "tracked_sensitive_extension_count" in source
    assert "runtime_literal_finding_count" in source


def test_security_audit_separates_synthetic_test_literals() -> None:
    source = _read("audit_security.ps1")
    assert 'Where-Object { $_.path -like "08_Tests/*" }' in source
    assert 'Where-Object { $_.path -notlike "08_Tests/*" }' in source
    assert "tracked_synthetic_literal_count" in source
    assert "@($trackedOperationalFindings).Count" in source


def test_security_audit_checks_process_user_machine_scopes() -> None:
    source = _read("audit_security.ps1")
    assert 'foreach ($scope in @("Process", "User", "Machine"))' in source
    assert '"KIWOOM_APP_KEY", "KIWOOM_APP_SECRET"' in source
    assert "GetEnvironmentVariable($name, $scope)" in source


def test_offline_replay_harness_forces_no_credentials() -> None:
    source = _read("run_offline_replay_recovery.ps1")
    assert "$env:KIWOOM_APP_KEY = $null" in source
    assert "$env:KIWOOM_APP_SECRET = $null" in source
    assert 'replay_mode = "OFFLINE_NO_CREDENTIALS"' in source
    assert "credentials_present = $false" in source
    assert "execution_enabled = $false" in source
    assert "orders_authorized = $false" in source
    assert "network_required = $false" in source


def test_offline_replay_harness_covers_three_representative_paths_twice() -> None:
    source = _read("run_offline_replay_recovery.ps1")
    assert "replay_market_snapshot_production.py" in source
    assert "replay_realtime_0b0d_normalizer_quality.py" in source
    assert "replay_openapi_futures_normalizer_quality.py" in source
    assert "semantic_hash_a" in source
    assert "semantic_hash_b" in source
    assert "hash_equal" in source
    assert '"--source-verification", "DIRECT_RUNTIME"' in source
    assert '"--continuity-status", "CONTIGUOUS"' in source


def test_offline_replay_harness_requires_all_paths_to_pass() -> None:
    source = _read("run_offline_replay_recovery.ps1")
    assert "$marketPass -and $realtimePass -and $openapiPass" in source
    assert 'verdict = $(if (' in source
    assert 'if ($summary.verdict -ne "PASS") { exit 1 }' in source
