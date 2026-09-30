from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "run_failure_recovery_test.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_failure_recovery_harness_exists_and_is_offline_safe() -> None:
    source = _source()
    assert "Assert-CleanStoppedBaseline" in source
    assert "REST credentials must not be present" in source
    assert "automatic_recovery_enabled = $false" in source
    assert "execution_enabled = $false" in source
    assert "orders_authorized = $false" in source
    assert "-NoLoginRequest" in source
def test_failure_recovery_harness_covers_core_process_scenarios() -> None:
    source = _source()
    for scenario in (
        "STALE_PID_CLEANUP",
        "PID_MISMATCH_REFUSAL",
        "UNMANAGED_PORT_CONFLICT",
        "CONSUMER_CRASH_MANUAL_RESTART",
        "ADAPTER_CRASH_MANUAL_RESTART",
    ):
        assert scenario in source


def test_failure_recovery_harness_is_fail_closed() -> None:
    source = _source()
    assert "already in use by an unmanaged process" in source
    assert 'final_overall = $finalStatus.overall' in source
    assert 'finalStatus.overall -eq "STOPPED"' in source
    assert 'verdict = $(if ($failedCount -eq 0' in source
    assert 'if ($summary.verdict -ne "PASS") { exit 1 }' in source
