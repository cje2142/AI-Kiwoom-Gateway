from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.synthetic_openapi_application import (
    compose_synthetic_openapi_storage_application,
)
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


INSTALLATION_ID = "00000000-0000-4000-8000-0000000000aa"
EPOCH_A = "00000000-0000-4000-8000-0000000000a1"
EPOCH_B = "00000000-0000-4000-8000-0000000000b2"
IDENTITY_A = f"{INSTALLATION_ID}/{EPOCH_A}"
IDENTITY_B = f"{INSTALLATION_ID}/{EPOCH_B}"
COLLECTOR_ID = "kiwoom-openapi-windows-futures"


class FakeAdapterClient:
    """In-memory Adapter endpoint; never opens a socket."""

    def __init__(
        self,
        events: list[str],
        *,
        source_identity: str,
        start_sequence: int = 1,
    ) -> None:
        self.events = events
        self.source_identity = source_identity
        self.start_sequence = start_sequence
        self.closed = False
        self.calls: list[tuple[int, int]] = []
        self.sent = False
        self.runtime = None

    async def events_after(self, after_sequence: int, *, limit: int = 500):
        from ai_kiwoom_gateway.openapi_windows.client import AdapterEventBatch

        self.events.append("adapter.poll")
        self.calls.append((after_sequence, limit))
        if not self.sent:
            self.sent = True
            sequence = max(after_sequence + 1, self.start_sequence)
            event = {
                "SchemaVersion": "0.1",
                "SourceIdentity": self.source_identity,
                "EventType": "FUTURES_TRADE_RAW",
                "Symbol": "A016C000",
                "RealType": "선물시세",
                "AdapterSequence": sequence,
                "ReceivedAt": datetime.now(timezone.utc).isoformat(),
                "Fields": {"20": "010000", "15": "+1"},
                "SourceVerification": "SYNTHETIC_TEST_ONLY",
                "ExecutionEnabled": False,
            }
            return AdapterEventBatch(
                source_identity=self.source_identity,
                after_sequence=after_sequence,
                oldest_sequence=sequence,
                latest_sequence=sequence,
                overflow_detected=False,
                events=(event,),
                event_count=1,
            )
        return AdapterEventBatch(
            source_identity=self.source_identity,
            after_sequence=after_sequence,
            oldest_sequence=None,
            latest_sequence=after_sequence,
            overflow_detected=False,
            events=(),
            event_count=0,
        )

    async def aclose(self) -> None:
        state = self.runtime.state if self.runtime is not None else "UNBOUND"
        self.events.append(f"adapter.close:{state}")
        self.closed = True


def _seed_checkpoint(
    database_path: Path,
    schema_path: Path,
    *,
    source_identity: str,
    initial_sequence: int,
) -> None:
    store = SQLiteStore.open(database_path)
    try:
        store.initialize_schema(schema_path, expected_version="0.2")
        store.initialize_source_cursor_checkpoint(
            source_identity=source_identity,
            collector_id=COLLECTOR_ID,
            initial_sequence=initial_sequence,
        )
    finally:
        store.close()


def _application(
    tmp_path: Path,
    *,
    session_id: str,
    identity: str,
    start_sequence: int = 1,
    initial_cursor_checkpoints: dict[str, int] | None = None,
):
    events: list[str] = []
    client = FakeAdapterClient(
        events,
        source_identity=identity,
        start_sequence=start_sequence,
    )
    app = compose_synthetic_openapi_storage_application(
        disposable_root=tmp_path,
        session_id=session_id,
        fake_adapter_client=client,
        source_identity=identity,
        interval_sec=0.01,
        batch_limit=10,
        initial_cursor_checkpoints=initial_cursor_checkpoints,
    )
    client.runtime = app.runtime
    return app, client, events


@pytest.mark.asyncio
async def test_fake_adapter_factory_runs_real_runner_through_writer_and_closes_in_order(tmp_path):
    events: list[str] = []
    client = FakeAdapterClient(events, source_identity=IDENTITY_A)

    app = compose_synthetic_openapi_storage_application(
        disposable_root=tmp_path,
        session_id="c2-c3-synthetic",
        fake_adapter_client=client,
        source_identity=IDENTITY_A,
        interval_sec=0.01,
        batch_limit=10,
        initial_cursor_checkpoints={IDENTITY_A: 0},
    )

    client.runtime = app.runtime

    assert app.runtime.state == "NEW"
    assert app.host.state == "NEW"
    assert app.collector.source_identity is None
    assert client.calls == []
    assert events == []
    assert not (tmp_path / "storage_raw.sqlite3").exists()
    assert tuple(binding.name for binding in app.host._runners) == (
        "synthetic-openapi-futures",
    )

    import ast
    factory_path = (
        Path(__file__).resolve().parents[2]
        / "04_Core" / "src" / "ai_kiwoom_gateway"
        / "runtime" / "synthetic_openapi_application.py"
    )
    factory_tree = ast.parse(factory_path.read_text(encoding="utf-8"))
    imported_modules = set()
    for node in ast.walk(factory_tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported_modules.add(node.module)
        elif isinstance(node, ast.Import):
            imported_modules.update(alias.name for alias in node.names)
    assert not any(name.startswith("ai_kiwoom_gateway.consumer") for name in imported_modules)

    await app.start()
    try:
        assert app.runtime.state == "RUNNING"
        assert app.host.state == "RUNNING"
        assert app.collector.source_identity == IDENTITY_A
        assert app.collector._submit == app.runtime.writer.submit

        for _ in range(200):
            if app.collector.last_persisted_sequence == 1:
                break
            await asyncio.sleep(0.005)

        assert app.collector.last_persisted_sequence == 1
        assert app.runner.state == "RUNNING"
        assert client.calls[0] == (0, 10)
        assert "adapter.poll" in events
        assert app.runtime.store.load_source_cursor_checkpoint(
            source_identity=IDENTITY_A,
            collector_id=COLLECTOR_ID,
        ) == 1

        raw = app.runtime.store.connection.execute(
            "SELECT collector_id, collector_sequence, source_channel, capture_type "
            "FROM raw_capture"
        ).fetchone()
        assert tuple(raw) == (
            COLLECTOR_ID,
            1,
            "KIWOOM_OPENAPI_PLUS",
            "RAW_REALTIME_EVENT",
        )
        assert app.host.health_snapshot["healthy"] is True
    finally:
        await app.stop()

    assert app.host.state == "CLOSED"
    assert app.runtime.state == "CLOSED"
    assert app.runner.state == "CANCELLED"
    assert client.closed is True
    assert events[-1] == "adapter.close:RUNNING"

    check = sqlite3.connect(tmp_path / "storage_raw.sqlite3")
    try:
        session = check.execute(
            "SELECT status FROM capture_session WHERE session_id=?",
            ("c2-c3-synthetic",),
        ).fetchone()
        assert session == ("CLOSED",)
        raw_count = check.execute("SELECT COUNT(*) FROM raw_capture").fetchone()[0]
        assert raw_count == 1
        checkpoint = check.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
            "WHERE source_identity=? AND collector_id=?",
            (IDENTITY_A, COLLECTOR_ID),
        ).fetchone()
        assert checkpoint == (1,)
    finally:
        check.close()


@pytest.mark.asyncio
async def test_new_epoch_never_reuses_previous_epoch_checkpoint(tmp_path):
    schema_path = (
        Path(__file__).resolve().parents[2]
        / "04_Core" / "storage" / "schema_v0.2.sql"
    )
    app_root = tmp_path / "epoch-switch"
    app_root.mkdir()
    app, client, events = _application(
        app_root,
        session_id="epoch-b-missing-checkpoint",
        identity=IDENTITY_B,
        start_sequence=8,
        initial_cursor_checkpoints={IDENTITY_A: 7},
    )
    database_path = app.runtime._config.database_path

    # The old stream has a checkpoint. The new process epoch has none.
    try:
        with pytest.raises(StorageError, match="checkpoint is missing"):
            await app.start()

        # Host startup rolls the Runtime back and closes it after the missing
        # checkpoint is rejected; no capture session or Runner is started.
        assert app.runtime.state == "CLOSED"
        assert app.host.state == "FAILED"
        assert app.runner.state == "CLOSED"
        assert app.collector.source_identity is None
        assert client.calls == []
        assert "adapter.poll" not in events
        assert app.runtime._session_created is False
    finally:
        await app.stop()

    assert client.closed is True

    check = sqlite3.connect(database_path)
    try:
        rows = check.execute(
            "SELECT source_identity, last_adapter_sequence "
            "FROM source_cursor_checkpoint WHERE collector_id=?",
            (COLLECTOR_ID,),
        ).fetchall()
        assert rows == [(IDENTITY_A, 7)]
        sessions = check.execute(
            "SELECT COUNT(*) FROM capture_session "
            "WHERE session_id='epoch-b-missing-checkpoint'"
        ).fetchone()[0]
        assert sessions == 0
    finally:
        check.close()


@pytest.mark.asyncio
async def test_new_epoch_resumes_only_from_its_own_checkpoint(tmp_path):
    schema_path = (
        Path(__file__).resolve().parents[2]
        / "04_Core" / "storage" / "schema_v0.2.sql"
    )
    app_root = tmp_path / "epoch-specific-resume"
    app_root.mkdir()
    app, client, events = _application(
        app_root,
        session_id="epoch-b-own-checkpoint",
        identity=IDENTITY_B,
        start_sequence=21,
        initial_cursor_checkpoints={IDENTITY_A: 7, IDENTITY_B: 20},
    )
    database_path = app.runtime._config.database_path

    try:
        await app.start()
        assert app.runtime.state == "RUNNING"
        assert app.host.state == "RUNNING"
        assert app.collector.source_identity == IDENTITY_B
        assert app.collector.after_sequence == 20
        assert app.collector.last_persisted_sequence == 20

        for _ in range(200):
            if app.collector.last_persisted_sequence == 21:
                break
            await asyncio.sleep(0.005)

        assert client.calls[0] == (20, 10)
        assert app.collector.last_persisted_sequence == 21
        assert app.runtime.store.load_source_cursor_checkpoint(
            source_identity=IDENTITY_A,
            collector_id=COLLECTOR_ID,
        ) == 7
        assert app.runtime.store.load_source_cursor_checkpoint(
            source_identity=IDENTITY_B,
            collector_id=COLLECTOR_ID,
        ) == 21
        assert "adapter.poll" in events
    finally:
        await app.stop()

    assert app.host.state == "CLOSED"
    assert app.runtime.state == "CLOSED"
    assert client.closed is True


def test_synthetic_factory_rejects_repository_path_and_real_adapter_client(tmp_path):
    from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient

    class FakeAdapterClient:
        async def events_after(self, after_sequence: int, *, limit: int = 500):
            raise AssertionError("must not poll during construction")

    repository_root = Path(__file__).resolve().parents[2]
    with pytest.raises(ValueError, match="outside the repository"):
        compose_synthetic_openapi_storage_application(
            disposable_root=repository_root,
            session_id="unsafe-path",
            fake_adapter_client=FakeAdapterClient(),
        )

    real_client = OpenApiWindowsClient()
    try:
        with pytest.raises(TypeError, match="real OpenApiWindowsClient"):
            compose_synthetic_openapi_storage_application(
                disposable_root=tmp_path,
                session_id="real-client-rejected",
                fake_adapter_client=real_client,
            )
    finally:
        asyncio.run(real_client.aclose())


def test_c4_policy_artifacts_are_disabled_and_do_not_wire_existing_launcher():
    import json

    root = Path(__file__).resolve().parents[2]
    config_path = root / "10_Ops" / "config" / "storage_ingestion_host_v0.1.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["enabled"] is False
    assert config["activation_authorized"] is False
    assert config["mode"] == "SYNTHETIC_ONLY"
    assert config["production_path_allowed"] is False
    assert config["network_start_allowed"] is False
    assert config["oauth_allowed"] is False
    assert config["live_subscription_allowed"] is False
    assert config["schema_version"] == "0.2"
    assert config["schema_git_blob_sha"] == "b3875222347ad71d43ffc62a5744a1719940655b"
    assert config["openapi_source_identity"] is None

    launcher = (root / "10_Ops" / "scripts" / "start_gateway.ps1").read_text(
        encoding="utf-8"
    )
    assert "storage_ingestion_host" not in launcher
    assert "StorageIngestionHost" not in launcher

    preflight = root / "10_Ops" / "scripts" / "preflight_storage_ingestion_host.ps1"
    start = root / "10_Ops" / "scripts" / "start_storage_ingestion_host.ps1"
    stop = root / "10_Ops" / "scripts" / "stop_storage_ingestion_host.ps1"
    status = root / "10_Ops" / "scripts" / "status_storage_ingestion_host.ps1"
    assert preflight.is_file()
    assert start.is_file()
    assert stop.is_file()
    assert status.is_file()
    preflight_text = preflight.read_text(encoding="utf-8")
    start_text = start.read_text(encoding="utf-8")
    stop_text = stop.read_text(encoding="utf-8")
    status_text = status.read_text(encoding="utf-8")
    assert "Start-Process" not in preflight_text
    assert "Start-Process" not in status_text
    assert "hash-object" in preflight_text
    assert "schema_git_blob_sha" in preflight_text
    assert "ReparsePoint" in preflight_text
    assert "Get-Acl" in preflight_text
    assert "AvailableFreeSpace" in preflight_text
    assert "sqlite3.connect" not in preflight_text
    assert "mode=ro" not in preflight_text
    assert "acl_effective_write_access = 'NOT_PROVEN'" in preflight_text
    assert "AIKiwoomStorageHost" in start_text
    assert "activation_authorized" in start_text
    assert "production_path_allowed" in start_text
    assert "execution_enabled" in start_text
    assert "Start-Service -InputObject $service" in start_text
    assert "WaitForStatus" in start_text
    assert "Get-CimInstance -ClassName Win32_Service" in start_text
    assert "StartName" in start_text
    assert "NT AUTHORITY\\LocalService" in start_text
    assert "AIKiwoomStorageHost" in stop_text
    assert "Stop-Service -InputObject $service" in stop_text
    assert "WaitForStatus" in stop_text
    assert "Get-CimInstance -ClassName Win32_Service" in stop_text
    assert "StartName" in stop_text
    assert "NT AUTHORITY\\LocalService" in stop_text
    assert "Stop-Process" not in stop_text
    assert "Get-Service -Name $ServiceName" in status_text
    assert "Start-Service" not in status_text
    assert "Stop-Service" not in status_text
    assert "scm_service_state" in status_text
    assert "NOT_ESTABLISHED" in status_text
    assert "serviceReady" in status_text
    assert "OPENAPI_FUTURES_READ_ONLY" in status_text
