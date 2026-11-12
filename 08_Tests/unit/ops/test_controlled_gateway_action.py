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
    ):
        assert token in reconnect


def test_consumer_reconnect_preserves_opt_in_market_capture_configuration() -> None:
    import json

    reconnect = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    config = json.loads((ROOT / "10_Ops" / "config" / "ops_config_v0.1.json").read_text(encoding="utf-8-sig"))
    assert config["consumer"]["market_capture"]["enabled"] is False

    for token in (
        'PSObject.Properties["market_capture"]',
        'if ($null -ne $marketCaptureProperty -and [bool]$marketCaptureProperty.Value.enabled)',
        "consumer.market_capture.database_relative_path",
        "consumer.market_capture.max_age_sec",
        "consumer.market_capture.start_after_sequence",
        "consumer.market_capture.poll_sec",
        '"--market-capture-db"',
        '"--market-capture-max-age-sec"',
        '"--market-capture-start-after-sequence"',
        '"--market-capture-poll-sec"',
        'Join-Path $repo "04_Core\\src"',
        "Remove-Item Env:PYTHONPATH",
        "$env:PYTHONPATH = $previousPythonPath",
    ):
        assert token in reconnect

    for token in (
        '"--market-capture-db"',
        '"--market-capture-max-age-sec"',
        '"--market-capture-start-after-sequence"',
        '"--market-capture-poll-sec"',
    ):
        assert token in start

    # Reconnect must use the same strict canonical resolver as normal startup.
    assert "Resolve-RepoRelativeDbPath $repo $databaseRelativePath" in reconnect
    assert "Resolve-RepoRelativePath $repo $databaseRelativePath" not in reconnect
    assert reconnect.index("Resolve-RepoRelativeDbPath") < reconnect.index(
        'Stop-Process -Id $consumerState.Pid'
    )

    # The checked-in default must remain disabled and must not acquire guessed values.
    assert config["consumer"]["market_capture"]["database_relative_path"] == ""
    assert config["consumer"]["market_capture"]["max_age_sec"] is None
    assert config["consumer"]["market_capture"]["start_after_sequence"] is None


def test_raw_start_stop_scripts_remain_separate_from_controlled_wrapper() -> None:
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    stop = (SCRIPTS / "stop_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "controlled_gateway_action.ps1" not in start
    assert "controlled_gateway_action.ps1" not in stop
