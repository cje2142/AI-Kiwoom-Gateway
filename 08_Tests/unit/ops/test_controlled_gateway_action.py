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
        "Get-ConsumerLaunchArguments",
        "adapter_preserved = $true",
        "login_performed = $false",
    ):
        assert token in reconnect



def test_consumer_start_and_reconnect_share_market_capture_launch_arguments() -> None:
    common = (SCRIPTS / "Ops.Common.ps1").read_text(encoding="utf-8-sig")
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    reconnect = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")

    shared_builder = "$args = Get-ConsumerLaunchArguments -RepoRoot $repo -Config $config"
    assert shared_builder in start
    assert shared_builder in reconnect

    for token in (
        'PSObject.Properties["market_capture"]',
        "market_capture.enabled",
        "database_relative_path",
        "max_age_sec",
        "start_after_sequence",
        "poll_sec",
        "--market-capture-db",
        "--market-capture-max-age-sec",
        "--market-capture-start-after-sequence",
        "--market-capture-poll-sec",
        "Test-Path -LiteralPath",
    ):
        assert token in common


def test_raw_start_stop_scripts_remain_separate_from_controlled_wrapper() -> None:
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    stop = (SCRIPTS / "stop_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "controlled_gateway_action.ps1" not in start
    assert "controlled_gateway_action.ps1" not in stop
