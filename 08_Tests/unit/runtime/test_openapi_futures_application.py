from __future__ import annotations

from pathlib import PureWindowsPath

import pytest

from ai_kiwoom_gateway.runtime.openapi_futures_application import (
    OpenApiFuturesCompositionError,
    compose_openapi_futures_storage_application,
)
from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    OpenApiFuturesConfigSnapshot,
    StorageEnvironment,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
    StorageIngestionComponents,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding
from ai_kiwoom_gateway.runtime.storage_path_policy import StorageTargetPaths, StorageTargetState


ROOT = r"D:\\ApprovedStorage"
DB = ROOT + r"\\storage_raw.sqlite3"
SEGMENTS = ROOT + r"\\raw_segments"
SCHEMA_SHA = "b3875222347ad71d43ffc62a5744a1719940655b"
IDENTITY = "00000000-0000-4000-8000-0000000000aa/00000000-0000-4000-8000-0000000000a1"


class FakeAdapter:
    def __init__(self):
        self.calls = []

    async def events_after(self, after_sequence, *, limit=500):
        self.calls.append((after_sequence, limit))
        raise AssertionError("composition must not poll Adapter")

    async def aclose(self):
        self.calls.append("close")


class FakeCollector:
    def __init__(self, client):
        self.client = client
        self.collector_id = "kiwoom-openapi-windows-futures"
        self.source_identity = None


class FakeRunner:
    def __init__(self):
        self.run_calls = 0

    async def run(self):
        self.run_calls += 1


def make_config():
    storage_target = StorageTargetPaths(
        environment="VALIDATION",
        canonical_root=ROOT,
        database_path=DB,
        realtime_root=SEGMENTS,
        volume_identity="SYNTHETIC-VOLUME",
        database_exists=False,
        realtime_root_exists=False,
        state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
    )
    return OpenApiFuturesConfigSnapshot(
        environment=StorageEnvironment.VALIDATION,
        storage_target=storage_target,
        schema_path=r"D:\\repo\\04_Core\\storage\\schema_v0.2.sql",
        schema_version="0.2",
        schema_git_blob_sha=SCHEMA_SHA,
        source_identity=IDENTITY,
        collector_id="kiwoom-openapi-windows-futures",
        host_instance_id="host-test-1",
        release_evidence_id="release-evidence-test",
        config_hash="config-test",
    )


def make_runtime(tmp_path):
    config = StorageIngestionConfig(
        database_path=PureWindowsPath(DB).as_posix(),
        schema_path=str(tmp_path / "schema-do-not-open.sql"),
        realtime_root=PureWindowsPath(SEGMENTS).as_posix(),
        session_id="composition-test",
        gateway_version="test",
        config_hash="config-test",
        host_instance_id="host-test-1",
        schema_version="0.2",
        openapi_source_identity=IDENTITY,
    )
    def forbidden_store_factory(_path):
        raise AssertionError("composition must not invoke Store Factory")
    runtime = StorageIngestionRuntime(
        config,
        components=StorageIngestionComponents(),
        store_factory=forbidden_store_factory,
    )
    return runtime


def compose(runtime=None, adapter=None, collector=None, runner=None, binding=None):
    adapter = adapter or FakeAdapter()
    collector = collector or FakeCollector(adapter)
    runner = runner or FakeRunner()
    binding = binding or StorageRunnerBinding(
        name="openapi-futures",
        run=runner.run,
        close=adapter.aclose,
    )
    return compose_openapi_futures_storage_application(
        config=make_config(),
        runtime=runtime or make_runtime(__import__("pathlib").Path(".")),
        adapter_client=adapter,
        collector=collector,
        runner=runner,
        runner_binding=binding,
    )


def test_valid_composition_is_inert_and_preserves_exact_injected_dependencies(tmp_path):
    runtime = make_runtime(tmp_path)
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    app = compose(runtime=runtime, adapter=adapter, collector=collector, runner=runner, binding=binding)
    assert app.runtime is runtime
    assert app.adapter_client is adapter
    assert app.collector is collector
    assert app.runner is runner
    assert app.runner_binding is binding
    assert runtime.state == "NEW"
    assert adapter.calls == []
    assert runner.run_calls == 0
    assert not __import__("pathlib").Path(DB).exists()
    assert app.health_snapshot["composition_state"] == "COMPOSED_INERT"
    assert app.health_snapshot["ready_to_start"] is False


def test_runtime_factory_is_not_invoked_during_composition(tmp_path):
    runtime = make_runtime(tmp_path)
    compose(runtime=runtime)
    assert runtime.state == "NEW"
    assert runtime._store is None


def test_adapter_identity_is_not_polled_during_composition(tmp_path):
    adapter = FakeAdapter()
    compose(runtime=make_runtime(tmp_path), adapter=adapter)
    assert adapter.calls == []


def test_runner_is_not_started_and_host_lifecycle_is_not_invoked(tmp_path):
    runner = FakeRunner()
    compose(runtime=make_runtime(tmp_path), runner=runner)
    assert runner.run_calls == 0


def test_runtime_path_mismatch_fails_before_return(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime._config = StorageIngestionConfig(
        database_path=tmp_path / "different.sqlite",
        schema_path=tmp_path / "schema.sql",
        realtime_root=tmp_path / "segments",
        session_id="other",
        gateway_version="test",
        config_hash="test",
        host_instance_id="host-test-1",
        schema_version="0.2",
        openapi_source_identity=IDENTITY,
    )
    with pytest.raises(OpenApiFuturesCompositionError, match="database path"):
        compose(runtime=runtime)


def test_collector_adapter_mismatch_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(FakeAdapter())
    with pytest.raises(OpenApiFuturesCompositionError, match="injected Adapter"):
        compose(runtime=make_runtime(tmp_path), adapter=adapter, collector=collector)


def test_collector_id_mismatch_fails_closed(tmp_path):
    collector = FakeCollector(FakeAdapter())
    collector.collector_id = "wrong-collector"
    with pytest.raises(OpenApiFuturesCompositionError, match="Collector ID"):
        compose(runtime=make_runtime(tmp_path), collector=collector)


def test_source_identity_conflict_fails_closed(tmp_path):
    collector = FakeCollector(FakeAdapter())
    collector.source_identity = "other/epoch"
    with pytest.raises(OpenApiFuturesCompositionError, match="SourceIdentity"):
        compose(runtime=make_runtime(tmp_path), collector=collector)


def test_running_runtime_is_rejected(tmp_path):
    runtime = make_runtime(tmp_path)
    runtime._state = "RUNNING"
    with pytest.raises(OpenApiFuturesCompositionError, match="NEW"):
        compose(runtime=runtime)
