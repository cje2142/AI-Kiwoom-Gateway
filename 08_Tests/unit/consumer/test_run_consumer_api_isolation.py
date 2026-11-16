from __future__ import annotations

import ast
import asyncio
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



def test_actual_writer_manifest_is_accepted_by_consumer_identity_loader(
    tmp_path: Path, monkeypatch
) -> None:
    """Connect the real Writer manifest-building path to the Consumer parser."""
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

    operational_root = tmp_path
    writer_path = operational_root / "runtime_data" / "market_capture" / "market_raw.sqlite3"
    writer_path.parent.mkdir(parents=True)
    schema_path = ROOT / "04_Core" / "storage" / "schema_v0.1.sql"
    writer_store = SQLiteStore.open(writer_path)
    try:
        writer_store.initialize_schema(schema_path)
        expected_identity = writer_store.main_database_identity()
    finally:
        writer_store.close()
    run_stamp = "20261116T070000Z"
    manifest_path = (operational_root / "runtime_data" / "validation"
                     / f"market_snapshot_production_{run_stamp}" / "manifest.json")
    writer_file = ROOT / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    writer_spec = importlib.util.spec_from_file_location("gateway_writer_manifest_contract_test", writer_file)
    assert writer_spec is not None and writer_spec.loader is not None
    writer_module = importlib.util.module_from_spec(writer_spec)
    writer_spec.loader.exec_module(writer_module)

    class _FakeStore:
        identity_calls = 0
        connection = object()  # allocator is replaced below; only constructor wiring is under test
        def main_database_identity(self):
            self.identity_calls += 1
            return expected_identity
        def create_session(self, **_kwargs): return None
        def finish_session(self, **_kwargs): return None
        def close(self): return None
    fake_store = _FakeStore()
    class _FakeTransport:
        async def aclose(self): return None
    class _FakeWriter:
        async def start(self): return None
        async def stop(self): return None
    class _FakeCollector:
        def __init__(self, **_kwargs): self.calls = 0
        async def collect(self, request):
            self.calls += 1
            return SimpleNamespace(status="PERSISTED", capture_id=f"synthetic-capture-{self.calls}", store_sequence=self.calls)
    class _FakeRequest:
        def __init__(self, endpoint): self.source_endpoint = endpoint
    class _FakeSecrets:
        def get_app_key(self): return "test-key"
        def get_app_secret(self): return "test-secret"
    def _request(endpoint): return _FakeRequest(endpoint)

    monkeypatch.setattr(writer_module, "resolve_operational_db_path", lambda _relative, _root: writer_path)
    monkeypatch.setattr(writer_module, "SQLiteStore", SimpleNamespace(open=lambda _path, require_existing=False: fake_store))
    monkeypatch.setattr(writer_module, "_require_existing_raw_schema", lambda _store: None)
    monkeypatch.setattr(writer_module, "HttpxRestTransport", _FakeTransport)
    monkeypatch.setattr(writer_module, "StorageWriter", lambda *_args: _FakeWriter())
    monkeypatch.setattr(writer_module, "BaseRestCollector", _FakeCollector)
    monkeypatch.setattr(writer_module, "StoreSequenceAllocator", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(writer_module, "EnvironmentSecretProvider", lambda **_kwargs: _FakeSecrets())
    monkeypatch.setattr(writer_module, "KiwoomTokenIssuer", lambda **_kwargs: object())
    monkeypatch.setattr(writer_module, "TokenManager", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(writer_module, "validation_resolver", lambda *_args: object())
    monkeypatch.setattr(writer_module, "build_ka90005_request", lambda **_kwargs: _request("ka90005"))
    monkeypatch.setattr(writer_module, "build_ka20001_request", lambda **_kwargs: _request("ka20001"))
    monkeypatch.setattr(writer_module, "build_ka10051_request", lambda **_kwargs: _request("ka10051"))
    monkeypatch.setattr(
        writer_module, "datetime",
        SimpleNamespace(now=lambda *_args, **_kwargs: datetime(2026, 11, 16, 7, 0, 0, tzinfo=timezone.utc)),
    )
    args = SimpleNamespace(
        ack_read_only_production=True, operational_data_root=str(operational_root),
        db="runtime_data/market_capture/market_raw.sqlite3",
        credential_provider="environment", manifest="manifest.json",
    )
    assert asyncio.run(writer_module.run(args)) == 0
    assert fake_store.identity_calls == 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["status"] == "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS"
    assert manifest["payload_content_readback"] is False
    assert manifest["database_identity"] == expected_identity
    assert len(manifest["captures"]) == 6
    loaded_identity = _load_runner()._load_expected_database_identity(
        manifest_path, expected_database_path=writer_path
    )
    assert loaded_identity == expected_identity
