from __future__ import annotations

from dataclasses import replace
from pathlib import Path, PureWindowsPath

import pytest

from ai_kiwoom_gateway.runtime.openapi_futures_application import (
    OpenApiFuturesCompositionError,
    OpenApiFuturesStorageApplication,
    build_openapi_futures_storage_application,
    compose_openapi_futures_storage_application,
    run_openapi_futures_storage_service,
)
from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    ExistingDatabaseOpenEvidence,
    OpenApiFuturesConfigSnapshot,
    StorageActivationEvidence,
    authorize_storage_activation,
    authorize_existing_storage_open,
    StorageEnvironment,
)
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
    StorageIngestionComponents,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding
from ai_kiwoom_gateway.runtime.storage_path_policy import (
    StoragePathError,
    StorageTargetPaths,
    StorageTargetState,
    validate_storage_target,
)


ROOT = r"D:\ApprovedStorage"
DB = ROOT + r"\storage_raw.sqlite3"
SEGMENTS = ROOT + r"\raw_segments"
SCHEMA = r"D:\repo\04_Core\storage\schema_v0.2.sql"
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
        self._client = client
        self._collector_id = "kiwoom-openapi-windows-futures"
        self._source_identity = None

    def bind_storage_submitter(self, submitter):
        self._storage_submitter = submitter


class FakeRunner:
    def __init__(self):
        self.run_calls = 0

    async def run(self):
        self.run_calls += 1


class FakePathInspector:
    def __init__(self, *, root=ROOT, database_exists=False, realtime_root_exists=False):
        import ntpath

        self._norm = lambda value: ntpath.normcase(ntpath.normpath(str(value)))
        self.root = self._norm(root)
        self.database_path = self._norm(ntpath.join(root, "storage_raw.sqlite3"))
        self.realtime_root = self._norm(ntpath.join(root, "raw_segments"))
        self.database_exists = database_exists
        self.realtime_root_exists = realtime_root_exists

    def is_directory(self, path):
        value = self._norm(path)
        return value == self.root or (
            value == self.realtime_root and self.realtime_root_exists
        )

    def exists(self, path):
        value = self._norm(path)
        return value == self.root or (
            value == self.database_path and self.database_exists
        ) or (
            value == self.realtime_root and self.realtime_root_exists
        )

    def is_reparse_point(self, path):
        return False

    def volume_identity(self, path):
        return "SYNTHETIC-VOLUME"


def make_storage_target(*, root=ROOT, database_exists=False, realtime_root_exists=False):
    return validate_storage_target(
        environment="VALIDATION",
        approved_root=root,
        repository_root=r"D:\\repo",
        forbidden_database_paths=(r"D:\\legacy\\market_raw.sqlite3",),
        expected_volume_identity="SYNTHETIC-VOLUME",
        inspector=FakePathInspector(
            root=root,
            database_exists=database_exists,
            realtime_root_exists=realtime_root_exists,
        ),
    )


def make_config():
    storage_target = make_storage_target()
    return OpenApiFuturesConfigSnapshot(
        environment=StorageEnvironment.VALIDATION,
        storage_target=storage_target,
        schema_path=SCHEMA,
        schema_version="0.2",
        schema_git_blob_sha=SCHEMA_SHA,
        source_identity=IDENTITY,
        collector_id="kiwoom-openapi-windows-futures",
        host_instance_id="host-test-1",
        release_evidence_id="release-evidence-test",
        storage_target_id="storage-target-test",
        config_hash="config-test",
    )


def make_runtime(tmp_path, *, collector=None, database_path=None, realtime_root=None, schema_path=None, schema_version="0.2"):
    config = StorageIngestionConfig(
        database_path=database_path or PureWindowsPath(DB),
        schema_path=schema_path or PureWindowsPath(SCHEMA),
        realtime_root=realtime_root or PureWindowsPath(SEGMENTS),
        session_id="composition-test",
        gateway_version="test",
        config_hash="config-test",
        host_instance_id="host-test-1",
        schema_version=schema_version,
        openapi_source_identity=IDENTITY,
    )

    def forbidden_store_factory(_path):
        raise AssertionError("composition must not invoke Store Factory")

    return StorageIngestionRuntime(
        config,
        components=StorageIngestionComponents(
            realtime_collectors=(collector,) if collector is not None else ()
        ),
        store_factory=forbidden_store_factory,
    )


def make_capability(config=None, factory=None, *, volume_identity="SYNTHETIC-VOLUME"):
    selected_config = config or make_config()
    if factory is None:
        def factory(_path):
            raise AssertionError("Store Factory must not execute during composition")
    evidence = StorageActivationEvidence(
        approval_id="approval-test-only",
        storage_target_id=selected_config.storage_target_id,
        volume_identity=volume_identity,
        db_creation_authorization_id="db-create-test-only",
        store_factory_capability_id="store-capability-test",
    )
    return authorize_storage_activation(
        config=selected_config,
        evidence=evidence,
        store_factory=factory,
    )


def make_existing_capability(config, factory):
    evidence = ExistingDatabaseOpenEvidence(
        database_open_authorization_id="open-approval-test-only",
        storage_target_id=config.storage_target_id,
        volume_identity=config.storage_target.volume_identity,
        store_factory_capability_id="existing-store-capability-test",
        database_sha256="a" * 64,
        schema_version=config.schema_version,
        schema_git_blob_sha=config.schema_git_blob_sha,
        integrity_evidence_id="integrity-test-only",
        backup_restore_evidence_id="backup-restore-test-only",
        acl_write_probe_evidence_id="acl-probe-test-only",
        service_identity=r"NT AUTHORITY\LOCAL SERVICE",
    )
    return authorize_existing_storage_open(
        config=config,
        evidence=evidence,
        store_factory=factory,
    )


def compose(runtime=None, adapter=None, collector=None, runner=None, binding=None, tmp_path=None, capability=None):
    adapter = adapter or FakeAdapter()
    collector = collector or FakeCollector(adapter)
    runner = runner or FakeRunner()
    binding = binding or StorageRunnerBinding(
        name="openapi-futures",
        run=runner.run,
        close=adapter.aclose,
    )
    config = make_config()
    runtime = runtime or make_runtime(tmp_path or Path("."), collector=collector)
    return compose_openapi_futures_storage_application(
        config=config,
        runtime=runtime,
        adapter_client=adapter,
        collector=collector,
        runner=runner,
        runner_binding=binding,
        store_factory_capability=capability or make_capability(config, runtime._store_factory),
    )


def test_valid_composition_is_inert_and_preserves_exact_injected_dependencies(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    runner = FakeRunner()
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    app = compose(runtime=runtime, adapter=adapter, collector=collector, runner=runner, binding=binding)
    assert app.runtime is runtime
    assert app.adapter_client is adapter
    assert app.collector is collector
    assert app.runner is runner
    assert app.runner_binding is binding
    assert app.host_application.runtime is runtime
    assert app.host_application.host._runtime is runtime
    assert app.host_application.host._runners == (binding,)
    assert callable(app.start)
    assert callable(app.stop)
    assert app.host_application.host.state == "NEW"
    assert runtime.state == "NEW"
    assert adapter.calls == []
    assert runner.run_calls == 0
    assert app.health_snapshot["composition_state"] == "COMPOSED_INERT"
    assert app.health_snapshot["ready_to_start"] is False
    assert app.health_snapshot["readiness"] == "NOT_READY"
    assert app.health_snapshot["healthy"] is False
    assert app.health_snapshot["host"]["host_state"] == "NEW"


def test_ops_application_builder_composes_one_inert_runtime_and_runner():
    config = make_config()
    factory_calls = []

    def store_factory(path):
        factory_calls.append(path)
        raise AssertionError("Ops composition must not invoke Store Factory")

    capability = make_capability(config, store_factory)
    adapter = FakeAdapter()
    app = build_openapi_futures_storage_application(
        config=config,
        store_factory_capability=capability,
        session_id="ops-compose-test",
        adapter_client=adapter,
    )

    assert app.runtime.state == "NEW"
    assert app.host_application.host.state == "NEW"
    assert app.runner.state == "NEW"
    assert app.runtime._store_factory is store_factory
    assert app.runtime._store_factory_capability is capability
    assert app.health_snapshot["readiness"] == "NOT_READY"
    assert adapter.calls == []
    assert factory_calls == []


@pytest.mark.asyncio
async def test_service_application_delegates_start_and_stop_to_composed_host():
    class HostSpy:
        def __init__(self):
            self.calls = []

        async def start(self):
            self.calls.append(("start", None))

        async def stop(self, *, notes=None):
            self.calls.append(("stop", notes))

    host = HostSpy()
    app = OpenApiFuturesStorageApplication(
        config=make_config(),
        runtime=None,
        adapter_client=None,
        collector=None,
        runner=None,
        runner_binding=None,
        host_application=host,
    )

    await app.start()
    await app.stop(notes="test shutdown")

    assert host.calls == [("start", None), ("stop", "test shutdown")]


def test_scm_entrypoint_defers_composition_until_service_callback(monkeypatch):
    import ai_kiwoom_gateway.runtime.openapi_futures_application as application_module

    config = make_config()
    capability = make_capability(config)
    events = []
    captured = {}

    def client_factory():
        events.append("client-created")
        return FakeAdapter()

    def capture_dispatcher(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(
        application_module, "run_windows_storage_host_service", capture_dispatcher
    )
    run_openapi_futures_storage_service(
        service_name="AIKiwoomStorageHostTest",
        config=config,
        store_factory_capability=capability,
        session_id="scm-entrypoint-test",
        adapter_client_factory=client_factory,
    )

    assert events == []
    assert captured["service_name"] == "AIKiwoomStorageHostTest"
    assert captured["failure_reporter"] is None
    assert callable(captured["application_factory"])
    app = captured["application_factory"]()
    assert events == ["client-created"]
    assert app.runtime.state == "NEW"
    assert app.runner.state == "NEW"
    assert app.health_snapshot["readiness"] == "NOT_READY"


def test_runtime_factory_is_not_invoked_during_composition(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    compose(runtime=runtime, adapter=adapter, collector=collector)
    assert runtime.state == "NEW"
    assert runtime._store is None


def test_adapter_identity_is_not_polled_during_composition(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    compose(runtime=make_runtime(tmp_path, collector=collector), adapter=adapter, collector=collector)
    assert adapter.calls == []


def test_runner_is_not_started_and_host_lifecycle_is_not_invoked(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    app = compose(
        runtime=make_runtime(tmp_path, collector=collector),
        adapter=adapter,
        collector=collector,
        runner=runner,
    )
    assert runner.run_calls == 0
    assert app.host_application.host.state == "NEW"
    assert app.host_application.runtime.state == "NEW"


def test_runtime_path_mismatch_fails_before_return(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector, database_path=tmp_path / "different.sqlite")
    with pytest.raises(
        OpenApiFuturesCompositionError, match="Runtime database path does not match validated"
    ):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_collector_adapter_mismatch_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(FakeAdapter())
    runtime = make_runtime(tmp_path, collector=collector)
    with pytest.raises(OpenApiFuturesCompositionError, match="injected Adapter"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_collector_id_mismatch_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    collector._collector_id = "wrong-collector"
    runtime = make_runtime(tmp_path, collector=collector)
    with pytest.raises(OpenApiFuturesCompositionError, match="Collector ID"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_source_identity_conflict_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    collector._source_identity = "other/epoch"
    runtime = make_runtime(tmp_path, collector=collector)
    with pytest.raises(OpenApiFuturesCompositionError, match="SourceIdentity"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_running_runtime_is_rejected(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    runtime._state = "RUNNING"
    with pytest.raises(OpenApiFuturesCompositionError, match="NEW"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_runtime_schema_mismatch_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector, schema_version="0.1")
    with pytest.raises(OpenApiFuturesCompositionError, match="schema version"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_collector_not_in_runtime_components_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path)
    with pytest.raises(OpenApiFuturesCompositionError, match="exactly once"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_duplicate_collector_in_runtime_components_fails_closed(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    runtime._components = StorageIngestionComponents(realtime_collectors=(collector, collector))
    with pytest.raises(OpenApiFuturesCompositionError, match="exactly once"):
        compose(runtime=runtime, adapter=adapter, collector=collector)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("queue_maxsize", 2048, "queue_maxsize"),
        ("sequence_range_size", 20000, "sequence_range_size"),
        ("realtime_max_events", 25, "realtime_max_events"),
        ("config_hash", "different-config", "config_hash"),
        ("host_instance_id", "different-host", "host_instance_id"),
        ("openapi_source_identity", None, "SourceIdentity"),
    ],
)
def test_runtime_operational_config_mismatch_fails_closed(tmp_path, field, value, message):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    runtime._config = replace(runtime._config, **{field: value})
    with pytest.raises(OpenApiFuturesCompositionError, match=message):
        compose(runtime=runtime, adapter=adapter, collector=collector)


def test_ops_composition_rejects_missing_store_factory_capability(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    runtime = make_runtime(tmp_path, collector=collector)
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    with pytest.raises(OpenApiFuturesCompositionError, match="capability is required"):
        compose_openapi_futures_storage_application(
            config=make_config(),
            runtime=runtime,
            adapter_client=adapter,
            collector=collector,
            runner=runner,
            runner_binding=binding,
        )
    assert runtime.state == "NEW"
    assert runtime._store is None
    assert adapter.calls == []


def test_ops_composition_accepts_runtime_with_exact_capability_factory(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    config = make_config()
    capability_calls = []

    def authorized_factory(path):
        capability_calls.append(path)
        raise AssertionError("composition must never execute the factory")

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=PureWindowsPath(DB),
            schema_path=PureWindowsPath(SCHEMA),
            realtime_root=PureWindowsPath(SEGMENTS),
            session_id="composition-test",
            gateway_version="test",
            config_hash="config-test",
            host_instance_id="host-test-1",
            schema_version="0.2",
            openapi_source_identity=IDENTITY,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=authorized_factory,
    )
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    app = compose(
        runtime=runtime,
        adapter=adapter,
        collector=collector,
        runner=runner,
        binding=binding,
        capability=make_capability(config, authorized_factory),
    )
    assert app.runtime is runtime
    assert runtime.state == "NEW"
    assert runtime._store is None
    assert runtime._store_factory_capability is not None
    assert runtime._store_factory_capability.factory is authorized_factory
    assert capability_calls == []
    assert adapter.calls == []


def test_ops_composition_accepts_gate_a_existing_db_capability_inertly(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    config = replace(
        make_config(),
        storage_target=make_storage_target(database_exists=True, realtime_root_exists=True),
    )
    calls = []

    def existing_factory(path):
        calls.append(path)
        raise AssertionError("composition must not open the existing DB")

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=PureWindowsPath(DB),
            schema_path=PureWindowsPath(SCHEMA),
            realtime_root=PureWindowsPath(SEGMENTS),
            session_id="existing-composition-test",
            gateway_version="test",
            config_hash="config-test",
            host_instance_id="host-test-1",
            schema_version="0.2",
            openapi_source_identity=IDENTITY,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=existing_factory,
    )
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    capability = make_existing_capability(config, existing_factory)
    app = compose_openapi_futures_storage_application(
        config=config,
        runtime=runtime,
        adapter_client=adapter,
        collector=collector,
        runner=runner,
        runner_binding=binding,
        store_factory_capability=capability,
    )
    assert app.runtime is runtime
    assert runtime.state == "NEW"
    assert runtime._store is None
    assert runtime._store_factory_capability is capability
    assert calls == []
    assert adapter.calls == []


def test_ops_composition_rejects_capability_for_different_target(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runtime = make_runtime(tmp_path, collector=collector)
    runner = FakeRunner()
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    config = make_config()
    different_target = replace(
        config.storage_target,
        canonical_root=r"E:\\OtherStorage",
        database_path=r"E:\\OtherStorage\\storage_raw.sqlite3",
        realtime_root=r"E:\\OtherStorage\\raw_segments",
    )
    different_config = replace(config, storage_target=different_target)
    capability = make_capability(different_config)
    with pytest.raises(OpenApiFuturesCompositionError, match="does not match validated"):
        compose_openapi_futures_storage_application(
            config=config,
            runtime=runtime,
            adapter_client=adapter,
            collector=collector,
            runner=runner,
            runner_binding=binding,
            store_factory_capability=capability,
        )
    assert runtime.state == "NEW"
    assert runtime._store is None


def test_ops_composition_rejects_separate_storage_resources_owner(tmp_path):
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    runner = FakeRunner()
    runtime = make_runtime(tmp_path, collector=collector)
    runtime._storage_resources_factory = lambda: (_ for _ in ()).throw(
        AssertionError("second Storage resource owner must never be invoked")
    )
    binding = StorageRunnerBinding("openapi-futures", runner.run, adapter.aclose)
    with pytest.raises(OpenApiFuturesCompositionError, match="cannot coexist"):
        compose(
            runtime=runtime,
            adapter=adapter,
            collector=collector,
            runner=runner,
            binding=binding,
        )
    assert runtime.state == "NEW"
    assert runtime._store is None
    assert adapter.calls == []

def test_runtime_requires_capability_before_invoking_store_factory(tmp_path):
    import asyncio

    calls = []
    adapter = FakeAdapter()
    collector = FakeCollector(adapter)

    def factory(path):
        calls.append(path)
        raise AssertionError("Store Factory must not run without capability")

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=PureWindowsPath(DB),
            schema_path=PureWindowsPath(SCHEMA),
            realtime_root=PureWindowsPath(SEGMENTS),
            session_id="composition-test",
            gateway_version="test",
            config_hash="config-test",
            host_instance_id="host-test-1",
            schema_version="0.2",
            openapi_source_identity=IDENTITY,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=factory,
    )
    # Explicit OpenAPI v0.2 + SourceIdentity opts into G1 activation.
    with pytest.raises(StorageError, match="capability is missing"):
        asyncio.run(runtime.start())
    assert calls == []
    assert runtime.state == "FAILED"
    assert runtime._store is None
    assert adapter.calls == []


def test_runtime_store_factory_boundary_rechecks_capability_and_target(tmp_path):
    import asyncio

    adapter = FakeAdapter()
    collector = FakeCollector(adapter)
    config = make_config()
    factory_calls = []

    def factory(path):
        factory_calls.append(path)
        raise AssertionError("target capability mismatch must stop before Factory call")

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=PureWindowsPath(r"D:\\DifferentRoot\\storage_raw.sqlite3"),
            schema_path=PureWindowsPath(SCHEMA),
            realtime_root=PureWindowsPath(SEGMENTS),
            session_id="composition-test",
            gateway_version="test",
            config_hash="config-test",
            host_instance_id="host-test-1",
            schema_version="0.2",
            openapi_source_identity=IDENTITY,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=factory,
    )
    capability = make_capability(config, factory)
    with pytest.raises(StorageError, match="database path"):
        runtime.bind_store_factory_capability(capability)
    with pytest.raises(StorageError, match="capability is missing"):
        asyncio.run(runtime.start())
    assert factory_calls == []
    assert runtime._store is None
    assert runtime.state == "FAILED"


def test_runtime_accepts_capability_binding_without_invoking_factory(tmp_path):
    config = make_config()
    factory_calls = []

    def factory(path):
        factory_calls.append(path)
        raise AssertionError("Runtime.start is not part of capability binding test")

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=PureWindowsPath(DB),
            schema_path=PureWindowsPath(SCHEMA),
            realtime_root=PureWindowsPath(SEGMENTS),
            session_id="composition-test",
            gateway_version="test",
            config_hash="config-test",
            host_instance_id="host-test-1",
            schema_version="0.2",
            openapi_source_identity=IDENTITY,
        ),
        components=StorageIngestionComponents(),
        store_factory=factory,
    )
    runtime.bind_store_factory_capability(make_capability(config, factory))
    assert runtime.state == "NEW"
    assert runtime._store is None
    assert factory_calls == []
