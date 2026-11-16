from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"


def test_controlled_wrapper_preserves_manual_and_fail_closed_boundaries() -> None:
    wrapper = (SCRIPTS / "controlled_gateway_action.ps1").read_text(encoding="utf-8-sig")
    reconnect = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")

    for token in (
        "shared_gateway_guard.ps1",
        "OperatorApproved",
        "effective_allowed",
        "No process control performed",
        "stop_gateway.ps1",
        "start_gateway.ps1",
        "manual_login_required = $true",
        "execution_used = $false",
        "orders_used = $false",
    ):
        assert token in wrapper

    for token in (
        "Adapter READY / PRODUCTION / realtime registered / execution disabled",
        "Stop-Process",
        "Remove-PidRecord",
        "run_consumer_api.py",
        "adapter_preserved = $true",
        "login_performed = $false",
        "market_capture.operational_data_root",
        "--market-capture-operational-data-root",
        "resolve_operational_db_path",
        "Python operational DB path validation failed; refusing Consumer transition",
        "market_capture.database_relative_path must use the approved canonical relative path",
    ):
        assert token in reconnect


def test_raw_start_stop_scripts_remain_separate_from_controlled_wrapper() -> None:
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    stop = (SCRIPTS / "stop_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "controlled_gateway_action.ps1" not in start
    assert "controlled_gateway_action.ps1" not in stop



def test_consumer_root_preflight_precedes_any_stop():
    reconnect = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")
    assert reconnect.index("$marketCaptureArgs = @()") < reconnect.index("Stop-Process")
    assert reconnect.index("approved operational Raw DB does not exist") < reconnect.index("Stop-Process")
    assert "--market-capture-operational-data-root" in reconnect
    assert reconnect.index("resolve_operational_db_path") < reconnect.index("Stop-Process")
