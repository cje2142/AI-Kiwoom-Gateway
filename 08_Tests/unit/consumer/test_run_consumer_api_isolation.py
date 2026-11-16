from __future__ import annotations

import ast
import importlib.util
import json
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

def test_market_capture_identity_manifest_requires_successful_read_only_capture(
    tmp_path: Path,
) -> None:
    runner = _load_runner()
    identity = {
        "database_name": "main",
        "database_path": str(tmp_path / "raw.sqlite3"),
        "identity_method": "WINDOWS_VOLUME_SERIAL_FILE_INDEX",
        "volume_serial": "00000001",
        "file_index": "0000000000000002",
        "identity_key": "00000001:0000000000000002",
    }
    manifest_path = tmp_path / "manifest.json"
    manifest = {
        "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "payload_content_readback": False,
        "database_identity": identity,
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    assert runner._load_expected_database_identity(
        manifest_path,
        expected_database_path=identity["database_path"],
    ) == identity

    manifest["status"] = "MARKET_SNAPSHOT_RAW_PERSISTENCE_INCOMPLETE"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    try:
        runner._load_expected_database_identity(manifest_path)
    except SystemExit as exc:
        assert "read-only capture invariants" in str(exc)
    else:
        raise AssertionError("incomplete capture manifest must be rejected")


def test_market_capture_identity_manifest_rejects_inconsistent_file_identity(
    tmp_path: Path,
) -> None:
    runner = _load_runner()
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps({
            "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
            "environment": "PRODUCTION",
            "read_only": True,
            "execution_enabled": False,
            "payload_content_readback": False,
            "database_identity": {
                "database_name": "main",
                "database_path": str(tmp_path / "raw.sqlite3"),
                "identity_method": "WINDOWS_VOLUME_SERIAL_FILE_INDEX",
                "volume_serial": "00000001",
                "file_index": "0000000000000002",
                "identity_key": "00000001:0000000000000003",
            },
        }),
        encoding="utf-8",
    )
    try:
        runner._load_expected_database_identity(manifest_path)
    except SystemExit as exc:
        assert "fields are inconsistent" in str(exc)
    else:
        raise AssertionError("inconsistent physical identity must be rejected")

def test_market_capture_identity_manifest_rejects_database_path_mismatch(
    tmp_path: Path,
) -> None:
    runner = _load_runner()
    writer_path = tmp_path / "writer.sqlite3"
    manifest_path = tmp_path / "manifest.json"
    manifest = {
        "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "payload_content_readback": False,
        "database_identity": {
            "database_name": "main",
            "database_path": str(writer_path),
            "identity_method": "WINDOWS_VOLUME_SERIAL_FILE_INDEX",
            "volume_serial": "00000001",
            "file_index": "0000000000000002",
            "identity_key": "00000001:0000000000000002",
        },
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    try:
        runner._load_expected_database_identity(
            manifest_path,
            expected_database_path=tmp_path / "consumer.sqlite3",
        )
    except SystemExit as exc:
        assert "does not match canonical Consumer database path" in str(exc)
    else:
        raise AssertionError("manifest and Consumer DB path mismatch must fail closed")

