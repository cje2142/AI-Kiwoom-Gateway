from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
RUNNER = ROOT / "09_Validation" / "tools" / "run_consumer_api.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("gateway_run_consumer_api", RUNNER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_disable_openapi_bridges_flag_is_opt_in(monkeypatch) -> None:
    runner = _load_runner()

    monkeypatch.setattr(sys, "argv", [str(RUNNER)])
    assert runner.parse_args().disable_openapi_bridges is False

    monkeypatch.setattr(
        sys,
        "argv",
        [str(RUNNER), "--disable-openapi-bridges"],
    )
    assert runner.parse_args().disable_openapi_bridges is True


def test_bridge_opt_out_does_not_disable_market_capture_poller() -> None:
    tree = ast.parse(RUNNER.read_text(encoding="utf-8"))
    startup = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_start_bridge"
    )

    top_level_ifs = [
        node for node in startup.body if isinstance(node, ast.If)
    ]
    bridge_gate = next(
        node
        for node in top_level_ifs
        if isinstance(node.test, ast.UnaryOp)
        and isinstance(node.test.op, ast.Not)
        and isinstance(node.test.operand, ast.Attribute)
        and node.test.operand.attr == "disable_openapi_bridges"
    )
    poller_gate = next(
        node
        for node in top_level_ifs
        if isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "market_poller"
    )

    bridge_source = ast.unparse(bridge_gate)
    poller_source = ast.unparse(poller_gate)
    assert "bridge.run()" in bridge_source
    assert "stock_bridge.run()" in bridge_source
    assert "market_poller.run()" not in bridge_source
    assert "market_poller.run()" in poller_source


def test_market_capture_cli_accepts_explicit_operational_root(monkeypatch) -> None:
    runner = _load_runner()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(RUNNER),
            "--market-capture-db",
            "runtime_data/market_capture/market_raw.sqlite3",
            "--market-capture-operational-data-root",
            r"D:\chatgpr\AI-Kiwoom-Gateway",
            "--market-capture-max-age-sec",
            "300",
            "--market-capture-start-after-sequence",
            "0",
        ],
    )
    args = runner.parse_args()
    assert args.market_capture_operational_data_root == r"D:\chatgpr\AI-Kiwoom-Gateway"



def test_market_capture_refuses_missing_operational_root_before_startup(monkeypatch) -> None:
    runner = _load_runner()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(RUNNER),
            "--market-capture-db",
            "runtime_data/market_capture/market_raw.sqlite3",
            "--market-capture-max-age-sec",
            "300",
            "--market-capture-start-after-sequence",
            "0",
        ],
    )
    try:
        runner.main()
    except SystemExit as exc:
        assert "--market-capture-operational-data-root is required" in str(exc)
    else:
        raise AssertionError("Consumer must fail closed without an explicit operational root")


def test_operational_root_argument_is_rejected_without_database(monkeypatch) -> None:
    runner = _load_runner()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(RUNNER),
            "--market-capture-operational-data-root",
            r"D:\chatgpr\AI-Kiwoom-Gateway",
        ],
    )
    try:
        runner.main()
    except SystemExit as exc:
        assert "require --market-capture-db" in str(exc)
    else:
        raise AssertionError("Consumer must reject a detached operational root")
