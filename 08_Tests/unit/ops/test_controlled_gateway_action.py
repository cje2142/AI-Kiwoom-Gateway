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


def test_consumer_start_and_reconnect_require_explicit_operational_root() -> None:
    import json

    reconnect = (SCRIPTS / "restart_consumer.ps1").read_text(encoding="utf-8-sig")
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    common = (SCRIPTS / "Ops.Common.ps1").read_text(encoding="utf-8-sig")
    config = json.loads((ROOT / "10_Ops" / "config" / "ops_config_v0.1.json").read_text(encoding="utf-8-sig"))
    market = config["consumer"]["market_capture"]
    assert market["enabled"] is False
    assert market["operational_data_root"] == ""

    for source in (reconnect, start):
        for token in (
            "consumer.market_capture.operational_data_root",
            "Resolve-GatewayOperationalDbPath $operationalDataRoot $databaseRelativePath",
            '"--market-capture-db-root", $operationalDataRoot',
            '"--market-capture-db"',
            '"--market-capture-max-age-sec"',
            '"--market-capture-start-after-sequence"',
            '"--market-capture-poll-sec"',
        ):
            assert token in source
        assert source.index("Resolve-GatewayOperationalDbPath") < source.index(
            "Start-Process -FilePath $python"
        )

    for token in (
        "function Resolve-GatewayOperationalDbPath",
        'Join-Path $root ".git"',
        "10_Ops\\config\\ops_config_v0.1.json",
        "03_Config\\gateway_config.example.json",
        "Resolve-RepoRelativeDbPath $root $RelativePath",
    ):
        assert token in common


def test_raw_start_stop_scripts_remain_separate_from_controlled_wrapper() -> None:
    start = (SCRIPTS / "start_gateway.ps1").read_text(encoding="utf-8-sig")
    stop = (SCRIPTS / "stop_gateway.ps1").read_text(encoding="utf-8-sig")
    assert "controlled_gateway_action.ps1" not in start
    assert "controlled_gateway_action.ps1" not in stop
