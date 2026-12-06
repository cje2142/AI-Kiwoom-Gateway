from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)


def _config(tmp_path, session_id="host-session"):
    return StorageIngestionConfig(
        database_path=tmp_path / "host.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "raw",
        session_id=session_id,
        gateway_version="0.1.0-host-test",
        config_hash="synthetic-host",
        host_instance_id="pytest-host",
        queue_maxsize=4,
        sequence_range_size=4,
    )


def _capture(session_id: str, capture_id: str) -> PendingRawCapture:
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=capture_id,
        session_id=session_id,
        collector_id="host-test",
        collector_sequence=1,
        source="KIWOOM",
        source_channel="KIWOOM_REST",
        source_endpoint="synthetic",
        transport="REST",
        capture_type="RAW_REST_RESPONSE",
        asset_class=None,
        market=None,
        symbol=None,
        request_id=capture_id,
        subscription_id=None,
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="WIRE_EXACT",
        request_context={},
        payload_encoding="UTF8_TEXT",
        payload_raw=b"{}",
        payload_sha256="0" * 64,
        payload_size_bytes=2,
        transport_status="SYNTHETIC",
        validation={},
        metadata={},
    )


@pytest.mark.asyncio
async def test_host_starts_storage_before_runner_and_drains_before_store_close(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path))
    gate = asyncio.Event()
    events: list[str] = []

    async def run():
        assert runtime.state == "RUNNING"
        events.append("runner_started")
        await gate.wait()

    async def close():
        events.append("runner_closed")

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("fake", run, close),),
    )
    await host.start()
    assert host.state == "RUNNING"
    # Runner entry points execute as scheduled tasks; yield until the task
    # enters its run loop rather than assuming create_task runs inline.
    for _ in range(100):
        if events:
            break
        await asyncio.sleep(0)
    assert events == ["runner_started"]

    ack = await runtime.submit(_capture("host-session", "host-raw-1"))
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1

    await host.stop()
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    assert events == ["runner_started", "runner_closed"]

    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("host-session",),
        ).fetchone()
        assert row == ("CLOSED",)
        raw = connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture"
        ).fetchone()
        assert raw == ("host-raw-1", 1)
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_host_runner_close_failure_is_fail_closed_and_session_crashed(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-close-fail"))

    async def run():
        await asyncio.Event().wait()

    async def close():
        raise RuntimeError("synthetic runner close failure")

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("fake", run, close),),
    )
    await host.start()

    with pytest.raises(StorageError, match="shutdown failed"):
        await host.stop()

    assert host.state == "FAILED"
    assert runtime.state == "CLOSED"  # Runtime did drain/close; host still reports runner failure.
    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status, notes FROM capture_session WHERE session_id = ?",
            ("host-close-fail",),
        ).fetchone()
        # Host passes runner-close failure into Runtime finalization.
        assert row is not None
        assert row[0] == "CRASHED"
        assert "RuntimeError" in row[1]
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_host_storage_start_failure_never_starts_runner_and_rolls_back(tmp_path):
    class FailingRuntime:
        state = "NEW"

        async def start(self):
            self.state = "FAILED"
            raise RuntimeError("synthetic storage startup failure")

        async def stop(self, *, notes=None, force_crashed=False):
            self.state = "CLOSED"

    runtime = FailingRuntime()
    runner_started = False

    async def run():
        nonlocal runner_started
        runner_started = True
        await asyncio.Event().wait()

    async def close():
        return None

    host = StorageIngestionHost(
        runtime,  # type: ignore[arg-type]
        runners=(StorageRunnerBinding("must-not-start", run, close),),
    )
    with pytest.raises(RuntimeError, match="storage startup failure"):
        await host.start()

    assert host.state == "FAILED"
    assert runtime.state == "CLOSED"
    assert runner_started is False

@pytest.mark.asyncio
async def test_host_operation_gate_waits_for_inflight_rest_operation_before_writer_stop(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-inflight"))
    entered = asyncio.Event()
    release = asyncio.Event()
    events: list[str] = []

    async def operation():
        entered.set()
        await release.wait()
        ack = await runtime.submit(_capture("host-inflight", "inflight-raw"))
        events.append("operation_persisted")
        return ack

    async def runner():
        await asyncio.Event().wait()

    async def close():
        events.append("runner_closed")

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("idle", runner, close),),
    )
    await host.start()
    op_task = asyncio.create_task(host.run_operation(operation))
    await asyncio.wait_for(entered.wait(), timeout=1)

    stop_task = asyncio.create_task(host.stop())
    for _ in range(100):
        if host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    assert host.state == "STOPPING"
    assert host.active_operations == 1
    assert not stop_task.done()

    release.set()
    ack = await op_task
    await stop_task
    assert ack.status == "PERSISTED"
    assert events == ["runner_closed", "operation_persisted"]
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_host_rejects_new_operation_after_stop_gate_closes(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-gate-close"))

    async def runner():
        await asyncio.Event().wait()

    async def close():
        return None

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("idle", runner, close),),
    )
    await host.start()

    operation_task_entered = asyncio.Event()
    release = asyncio.Event()

    async def inflight():
        operation_task_entered.set()
        await release.wait()

    pending = asyncio.create_task(host.run_operation(inflight))
    await asyncio.wait_for(operation_task_entered.wait(), timeout=1)
    stopping = asyncio.create_task(host.stop())
    for _ in range(100):
        if host.state == "STOPPING":
            break
        await asyncio.sleep(0)

    with pytest.raises(StorageError, match="not accepting operations"):
        await host.run_operation(lambda: asyncio.sleep(0))
    release.set()
    await pending
    await stopping
    assert host.state == "CLOSED"

@pytest.mark.asyncio
async def test_host_health_snapshot_is_sanitized_and_tracks_queue_and_runner(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-health"))

    async def runner():
        await asyncio.Event().wait()

    async def close():
        return None

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("health-runner", runner, close),),
    )
    await host.start()
    try:
        snapshot = host.health_snapshot
        assert snapshot["host_state"] == "RUNNING"
        assert snapshot["healthy"] is True
        assert snapshot["active_operations"] == 0
        assert snapshot["runners"] == {"health-runner": "RUNNING"}
        storage = snapshot["runtime"]
        assert storage["runtime_state"] == "RUNNING"
        assert storage["writer_state"] == "RUNNING"
        assert storage["queue_depth"] == 0
        assert storage["queue_capacity"] == 4
        assert storage["session_status"] == "RUNNING"
        serialized = repr(snapshot)
        assert "database_path" not in serialized
        assert "payload_raw" not in serialized
        assert "authorization" not in serialized
    finally:
        await host.stop()


@pytest.mark.asyncio
async def test_host_reports_runner_failure_and_marks_storage_session_crashed(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-runner-fatal"))
    ready = asyncio.Event()
    fail = asyncio.Event()

    async def runner():
        ready.set()
        await fail.wait()
        raise RuntimeError("synthetic runner failure")

    async def close():
        return None

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("failing-runner", runner, close),),
    )
    await host.start()
    assert host.state == "RUNNING"
    fail.set()
    await asyncio.wait_for(ready.wait(), timeout=1)
    for _ in range(100):
        states = host.runner_states
        if states.get("failing-runner") == "FAILED":
            break
        await asyncio.sleep(0)

    assert host.runner_states["failing-runner"] == "FAILED"
    # A failed runner is never represented as healthy, even before stop.
    assert host.health_snapshot["healthy"] is False
    with pytest.raises(StorageError, match="shutdown failed"):
        await host.stop()

    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        status = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("host-runner-fatal",),
        ).fetchone()
        assert status == ("CRASHED",)
    finally:
        connection.close()

@pytest.mark.asyncio
async def test_host_with_real_realtime_runner_closes_blocked_receive_without_network(tmp_path):
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeFrame, RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner

    events: list[str] = []
    receive_entered = asyncio.Event()
    close_called = asyncio.Event()

    class FakeTransport:
        def __init__(self):
            self.connected = False

        @property
        def is_connected(self):
            return self.connected

        async def connect(self, *, api_path, access_token):
            events.append("transport_connect")
            self.connected = True

        async def send(self, payload):
            events.append("transport_send")

        async def receive(self):
            receive_entered.set()
            events.append("receive_waiting")
            await asyncio.Event().wait()
            return RealtimeFrame(payload={}, received_at=datetime.now(timezone.utc))

        async def close(self):
            events.append("transport_close")
            self.connected = False
            close_called.set()

    class FakeCollector:
        async def process_frame(self, frame, *, subscription):
            events.append("frame_processed")
            return []

    async def token_provider():
        events.append("token_requested")
        return "synthetic-token"

    transport = FakeTransport()
    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=FakeCollector(),
        token_provider=token_provider,
        max_reconnect_attempts=0,
    )
    subscription = RealtimeSubscription(
        subscription_id="synthetic-subscription",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    async def run_runner():
        return await runner.run(subscription=subscription)

    runtime = StorageIngestionRuntime(_config(tmp_path, "host-real-runner"))
    host = StorageIngestionHost(
        runtime,
        runners=(
            StorageRunnerBinding(
                "realtime",
                run_runner,
                runner.close,
            ),
        ),
    )

    await host.start()
    await asyncio.wait_for(receive_entered.wait(), timeout=1)
    assert events[:3] == [
        "token_requested",
        "transport_connect",
        "transport_send",
    ]
    assert "receive_waiting" in events

    await host.stop()

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    assert close_called.is_set()
    assert events.count("transport_close") == 1
    assert "frame_processed" not in events


@pytest.mark.asyncio
async def test_host_realtime_runner_close_failure_marks_session_crashed(tmp_path):
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner

    receive_entered = asyncio.Event()

    class FakeTransport:
        @property
        def is_connected(self):
            return True

        async def connect(self, *, api_path, access_token):
            return None

        async def send(self, payload):
            return None

        async def receive(self):
            receive_entered.set()
            await asyncio.Event().wait()

        async def close(self):
            raise RuntimeError("synthetic transport close failure")

    class FakeCollector:
        async def process_frame(self, frame, *, subscription):
            return []

    async def token_provider():
        return "synthetic-token"

    runner = RealtimeSubscriptionRunner(
        transport=FakeTransport(),
        collector=FakeCollector(),
        token_provider=token_provider,
        max_reconnect_attempts=0,
    )
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-real-runner-close-fail"))
    host = StorageIngestionHost(
        runtime,
        runners=(
            StorageRunnerBinding(
                "realtime",
                lambda: runner.run(
                    subscription=RealtimeSubscription(
                        subscription_id="synthetic-close-fail",
                        symbols=("005930",),
                        source_endpoints=("0B",),
                    )
                ),
                runner.close,
            ),
        ),
    )

    await host.start()
    await asyncio.wait_for(receive_entered.wait(), timeout=1)
    with pytest.raises(StorageError, match="shutdown failed"):
        await host.stop()

    assert host.state == "FAILED"
    assert runtime.state == "CLOSED"
    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("host-real-runner-close-fail",),
        ).fetchone()
        assert row == ("CRASHED",)
    finally:
        connection.close()

@pytest.mark.asyncio
async def test_host_registered_rest_collector_is_drained_before_writer_shutdown(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-rest-registered"))
    entered = asyncio.Event()
    release = asyncio.Event()
    events: list[str] = []

    class FakeRestCollector:
        _collector_id = "synthetic-rest"

        async def collect(self, request):
            events.append("collect_entered")
            entered.set()
            await release.wait()
            ack = await runtime.submit(
                _capture("host-rest-registered", "rest-inflight")
            )
            events.append("capture_persisted")
            return ack

    collector = FakeRestCollector()
    host = StorageIngestionHost(runtime, rest_collectors=(collector,))
    await host.start()

    collect_task = asyncio.create_task(
        host.collect_rest(collector, request={"synthetic": True})
    )
    await asyncio.wait_for(entered.wait(), timeout=1)

    stop_one = asyncio.create_task(host.stop())
    stop_two = asyncio.create_task(host.stop())
    for _ in range(100):
        if host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    assert host.state == "STOPPING"
    assert host.active_operations == 1
    assert not stop_one.done()
    assert not stop_two.done()

    release.set()
    result = await collect_task
    await asyncio.gather(stop_one, stop_two)

    assert result.status == "PERSISTED"
    assert events == ["collect_entered", "capture_persisted"]
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"

    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        stored = connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture"
        ).fetchone()
        status = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("host-rest-registered",),
        ).fetchone()
        assert stored == ("rest-inflight", 1)
        assert status == ("CLOSED",)
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_host_rejects_unregistered_rest_collector_and_after_stop_gate(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-rest-reject"))

    class FakeRestCollector:
        _collector_id = "synthetic-rest"

        async def collect(self, request):
            raise AssertionError("unregistered collector must not be called")

    registered = FakeRestCollector()
    unregistered = FakeRestCollector()
    unregistered._collector_id = "other-rest"
    host = StorageIngestionHost(runtime, rest_collectors=(registered,))
    await host.start()

    with pytest.raises(StorageError, match="not registered"):
        await host.collect_rest(unregistered, request={})

    await host.stop()
    with pytest.raises(StorageError, match="not accepting"):
        await host.collect_rest(registered, request={})
    assert host.state == "CLOSED"


def test_host_rejects_duplicate_or_invalid_rest_collector_registration(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-rest-config"))

    class Collector:
        _collector_id = "duplicate"

        async def collect(self, request):
            return None

    first = Collector()
    second = Collector()
    with pytest.raises(ValueError, match="duplicate REST collector id"):
        StorageIngestionHost(runtime, rest_collectors=(first, second))

    with pytest.raises(ValueError, match="non-empty _collector_id"):
        StorageIngestionHost(runtime, rest_collectors=(object(),))

@pytest.mark.asyncio
async def test_host_drain_admission_is_scoped_to_scheduler_submitter(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-drain-capability"))

    class FakeRestCollector:
        _collector_id = "scheduler-drain-capability"

        async def collect(self, request):
            return request

    collector = FakeRestCollector()
    host = StorageIngestionHost(runtime, rest_collectors=(collector,))
    scheduler_submitter = host.rest_submitter_for(collector)
    await host.start()
    await host.stop()

    # A direct ordinary Host API call cannot borrow the scheduler's drain
    # capability merely because this collector is registered.
    with pytest.raises(StorageError, match="not accepting"):
        await host.collect_rest(collector, {"request_id": "direct"})

    # The public Host API exposes no caller-controlled drain override.
    with pytest.raises(TypeError, match="unexpected keyword"):
        await host.collect_rest(
            collector, {"request_id": "forged"}, allow_drain=True
        )

    # The Host-generated callback is rejected after the drain window closes.
    with pytest.raises(StorageError, match="not accepting"):
        await scheduler_submitter({"request_id": "late-scheduler-call"})

    assert host.active_operations == 0
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_host_cancelled_stop_waiter_does_not_cancel_shared_shutdown(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-stop-waiter-cancel"))
    runner_started = asyncio.Event()
    close_entered = asyncio.Event()
    release_close = asyncio.Event()
    events: list[str] = []

    async def run():
        runner_started.set()
        await asyncio.Event().wait()

    async def close():
        events.append("close_entered")
        close_entered.set()
        await release_close.wait()
        events.append("close_completed")

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("cancel-waiter", run, close),),
    )
    await host.start()
    await asyncio.wait_for(runner_started.wait(), timeout=1)

    cancelled_waiter = asyncio.create_task(host.stop())
    await asyncio.wait_for(close_entered.wait(), timeout=1)
    cancelled_waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled_waiter

    surviving_waiter = asyncio.create_task(host.stop())
    await asyncio.sleep(0)
    assert host.state == "STOPPING"
    assert not surviving_waiter.done()
    assert runtime.state == "RUNNING"

    release_close.set()
    await surviving_waiter

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    assert events == ["close_entered", "close_completed"]


@pytest.mark.asyncio
async def test_host_start_failure_is_terminal_and_does_not_retry_runtime_start(tmp_path):
    class CountingFailingRuntime:
        def __init__(self):
            self.state = "NEW"
            self.start_calls = 0
            self.stop_calls = 0

        @property
        def health_snapshot(self):
            return {"healthy": False}

        async def start(self):
            self.start_calls += 1
            self.state = "FAILED"
            raise RuntimeError("synthetic startup failure")

        async def stop(self, *, notes=None, force_crashed=False):
            self.stop_calls += 1
            self.state = "CLOSED"

    runtime = CountingFailingRuntime()
    host = StorageIngestionHost(runtime)  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="synthetic startup failure"):
        await host.start()

    assert host.state == "FAILED"
    assert runtime.start_calls == 1
    assert runtime.stop_calls == 1

    with pytest.raises(StorageError, match="cannot start from FAILED"):
        await host.start()

    assert runtime.start_calls == 1
    assert runtime.stop_calls == 1



@pytest.mark.asyncio
async def test_host_rest_schedule_is_bound_to_host_gate_and_drained_before_runtime_stop(tmp_path):
    from ai_kiwoom_gateway.scheduling.rest_scheduler import RestScheduler

    runtime = StorageIngestionRuntime(_config(tmp_path, "host-rest-scheduler"))
    entered = asyncio.Event()
    release = asyncio.Event()
    events: list[str] = []

    class FakeRestCollector:
        _collector_id = "scheduler-rest"

        async def collect(self, request):
            events.append(f"collect_entered:{request['request_id']}")
            entered.set()
            if request["request_id"] == "synthetic":
                await release.wait()
            ack = await runtime.submit(
                _capture("host-rest-scheduler", f"scheduled-rest-{request['request_id']}")
            )
            events.append(f"persisted:{request['request_id']}")
            return ack

    collector = FakeRestCollector()
    host = StorageIngestionHost(runtime, rest_collectors=(collector,))
    schedule = host.rest_schedule(
        collector,
        schedule_id="synthetic-quotes",
        request_factory=lambda: {"request_id": "synthetic"},
        interval_sec=60,
    )
    scheduler = RestScheduler((schedule,), queue_maxsize=2)
    host.attach_rest_scheduler(scheduler)
    await host.start()
    await scheduler.start()
    await scheduler.wait_for_first_submission("synthetic-quotes", timeout=1)
    await asyncio.wait_for(entered.wait(), timeout=1)

    # Queue a second request while the first is in flight. Host shutdown must
    # stop new ticks, drain this accepted item, then close the Runtime.
    scheduler._queue.put_nowait((schedule, {"request_id": "queued"}))

    # Host owns Scheduler shutdown and drains the accepted REST operation
    # before it closes the Storage Runtime.
    host_stop = asyncio.create_task(host.stop())
    for _ in range(100):
        if host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    assert host.state == "STOPPING"
    assert scheduler.state == "STOPPING"
    assert host.active_operations == 1
    assert runtime.state == "RUNNING"

    release.set()
    await host_stop
    result = await scheduler.get_result()
    assert result.status == "COMPLETED"
    assert result.value.status == "PERSISTED"
    # The first result is returned by the first queued operation; the second
    # accepted item must also be persisted before Runtime closure.
    assert events == [
        "collect_entered:synthetic",
        "persisted:synthetic",
        "collect_entered:queued",
        "persisted:queued",
    ]
    assert scheduler.health_snapshot["completed"] == 2
    assert host.active_operations == 0

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"

    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        stored = connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert stored == [
            ("scheduled-rest-synthetic", 1),
            ("scheduled-rest-queued", 2),
        ]
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_host_rest_schedule_rejects_after_host_stop_and_direct_bypass_is_not_used(tmp_path):
    from ai_kiwoom_gateway.scheduling.rest_scheduler import RestScheduler

    runtime = StorageIngestionRuntime(_config(tmp_path, "host-rest-scheduler-stop"))
    called = False

    class FakeRestCollector:
        _collector_id = "scheduler-rest-stop"

        async def collect(self, request):
            nonlocal called
            called = True
            return "unexpected"

    collector = FakeRestCollector()
    host = StorageIngestionHost(runtime, rest_collectors=(collector,))
    schedule = host.rest_schedule(
        collector, schedule_id="after-stop",
        request_factory=lambda: {}, interval_sec=60,
    )
    scheduler = RestScheduler((schedule,))
    await host.start()
    await scheduler.start()
    await host.stop()

    with pytest.raises(StorageError, match="not accepting"):
        await schedule.submit({})
    assert called is False
    await scheduler.stop()
    assert host.state == "CLOSED"



@pytest.mark.asyncio
async def test_openapi_futures_poll_runner_is_host_owned_and_client_closes_before_runtime(tmp_path):
    from ai_kiwoom_gateway.runtime.openapi_futures_runner import (
        OpenApiFuturesPollingConfig, OpenApiFuturesPollingRunner,
    )
    from ai_kiwoom_gateway.collectors.openapi_futures import (
        OpenApiFuturesCollector,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import (
        StorageIngestionConfig, StorageIngestionComponents,
        StorageIngestionRuntime,
    )

    events = []
    async def submit(_capture, **_kwargs):
        raise AssertionError("polling is synthetic and empty")

    class EmptyAdapterClient:
        async def events_after(self, after_sequence, *, limit):
            from ai_kiwoom_gateway.openapi_windows.client import AdapterEventBatch
            return AdapterEventBatch(
                source_identity="adapter-host-test",
                after_sequence=after_sequence,
                oldest_sequence=None,
                latest_sequence=after_sequence,
                overflow_detected=False,
                events=(),
                event_count=0,
            )

        async def aclose(self):
            events.append(("client.closed", runtime.state))

    collector = OpenApiFuturesCollector(
        client=EmptyAdapterClient(), storage_submitter=submit,
        session_id="host-futures-session",
    )
    db_path = tmp_path / "host-futures-v02.sqlite3"
    seed = SQLiteStore.open(db_path)
    seed.initialize_schema("04_Core/storage/schema_v0.2.sql", expected_version="0.2")
    seed.initialize_source_cursor_checkpoint(
        source_identity="adapter-host-test",
        collector_id=collector.collector_id,
        initial_sequence=0,
    )
    seed.close()

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=tmp_path / "raw",
            session_id="host-futures-session",
            gateway_version="0.2-test",
            config_hash="synthetic-host",
            host_instance_id="pytest-host",
            schema_version="0.2",
            openapi_source_identity="adapter-host-test",
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
    )
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(30, 10)
    )

    async def run_runner():
        await runner.run()

    async def close_runner_and_client():
        events.append(("runner.close", runtime.state))
        await runner.close()
        events.append(("client.close", runtime.state))

    # Synthetic-only activation handle for this disposable test database.
    from ai_kiwoom_gateway.runtime.openapi_futures_config import (
        AuthorizedStoreFactoryCapability, StorageActivationEvidence,
    )
    from ai_kiwoom_gateway.runtime.storage_path_policy import (
        StorageTargetPaths, StorageTargetState,
    )
    capability_target = StorageTargetPaths(
        environment="VALIDATION",
        canonical_root=str(tmp_path),
        database_path=str(db_path),
        realtime_root=str(tmp_path / "raw"),
        volume_identity="SYNTHETIC-TEST-VOLUME",
        database_exists=False,
        realtime_root_exists=False,
        state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
        validation_marker="storage-path-policy-v1",
    )
    activation = StorageActivationEvidence(
        approval_id="synthetic-test-approval",
        storage_target_id="synthetic-test-target",
        volume_identity="SYNTHETIC-TEST-VOLUME",
        db_creation_authorization_id="synthetic-test-db-create",
        store_factory_capability_id="synthetic-test-store-capability",
    )
    capability = AuthorizedStoreFactoryCapability(
        capability_id=activation.store_factory_capability_id,
        target=capability_target,
        target_id=activation.storage_target_id,
        evidence=activation,
        factory=runtime._store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("openapi-futures", run_runner, close_runner_and_client),),
    )
    await host.start()
    for _ in range(100):
        if runner.state == "RUNNING":
            break
        await asyncio.sleep(0.001)
    assert runner.state == "RUNNING"
    assert collector.source_identity == "adapter-host-test"
    assert collector.after_sequence == 0

    await host.stop()
    assert runner.state == "CANCELLED"
    assert ("runner.close", "RUNNING") in events
    assert ("client.close", "RUNNING") in events
    assert runtime.state == "CLOSED"

@pytest.mark.asyncio
async def test_host_runner_persists_synthetic_openapi_event_and_resumes_checkpoint(tmp_path):
    from ai_kiwoom_gateway.openapi_windows.client import AdapterEventBatch
    from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
    from ai_kiwoom_gateway.runtime.openapi_futures_runner import (
        OpenApiFuturesPollingConfig,
        OpenApiFuturesPollingRunner,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionComponents

    db_path = tmp_path / "host-openapi-event.sqlite3"
    schema_path = "04_Core/storage/schema_v0.2.sql"
    source_identity = "synthetic-adapter-host-e2e"
    collector_id = "kiwoom-openapi-windows-futures"

    seed = SQLiteStore.open(db_path)
    seed.initialize_schema(schema_path, expected_version="0.2")
    seed.initialize_source_cursor_checkpoint(
        source_identity=source_identity,
        collector_id=collector_id,
        initial_sequence=0,
    )
    seed.close()

    class OneEventAdapterClient:
        def __init__(self):
            self.calls = []
            self.closed = False

        async def events_after(self, after_sequence, *, limit):
            self.calls.append((after_sequence, limit))
            if after_sequence == 0:
                event = {
                    "SchemaVersion": "0.1",
                    "EventType": "FUTURES_TRADE_RAW",
                    "Symbol": "A016C000",
                    "RealType": "선물시세",
                    "AdapterSequence": 1,
                    "ReceivedAt": "2026-12-05T01:00:00+00:00",
                    "Fields": {"20": "010000", "15": "+1"},
                    "SourceVerification": "SYNTHETIC_TEST_ONLY",
                    "SourceIdentity": source_identity,
                    "ExecutionEnabled": False,
                }
                return AdapterEventBatch(
                    source_identity=source_identity,
                    after_sequence=0, oldest_sequence=1, latest_sequence=1,
                    overflow_detected=False, events=(event,), event_count=1,
                )
            return AdapterEventBatch(
                source_identity=source_identity,
                after_sequence=after_sequence, oldest_sequence=None,
                latest_sequence=after_sequence, overflow_detected=False,
                events=(), event_count=0,
            )

        async def aclose(self):
            self.closed = True

    client = OneEventAdapterClient()
    collector = OpenApiFuturesCollector(
        client=client,
        storage_submitter=lambda *_args, **_kwargs: None,
        session_id="host-openapi-e2e-session",
        collector_id=collector_id,
    )
    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path=schema_path,
            realtime_root=tmp_path / "raw",
            session_id="host-openapi-e2e-session",
            gateway_version="0.2-test",
            config_hash="host-openapi-e2e",
            host_instance_id="pytest-host-e2e",
            schema_version="0.2",
            openapi_source_identity=source_identity,
            sequence_range_size=4,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
    )
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(0.01, 10)
    )

    async def run_runner():
        await runner.run()

    async def close_runner_and_client():
        await runner.close()
        await client.aclose()

    # Synthetic-only activation handle for this disposable test database.
    from ai_kiwoom_gateway.runtime.openapi_futures_config import (
        AuthorizedStoreFactoryCapability, StorageActivationEvidence,
    )
    from ai_kiwoom_gateway.runtime.storage_path_policy import (
        StorageTargetPaths, StorageTargetState,
    )
    capability_target = StorageTargetPaths(
        environment="VALIDATION",
        canonical_root=str(tmp_path),
        database_path=str(db_path),
        realtime_root=str(tmp_path / "raw"),
        volume_identity="SYNTHETIC-TEST-VOLUME",
        database_exists=False,
        realtime_root_exists=False,
        state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
        validation_marker="storage-path-policy-v1",
    )
    activation = StorageActivationEvidence(
        approval_id="synthetic-test-approval",
        storage_target_id="synthetic-test-target",
        volume_identity="SYNTHETIC-TEST-VOLUME",
        db_creation_authorization_id="synthetic-test-db-create",
        store_factory_capability_id="synthetic-test-store-capability",
    )
    capability = AuthorizedStoreFactoryCapability(
        capability_id=activation.store_factory_capability_id,
        target=capability_target,
        target_id=activation.storage_target_id,
        evidence=activation,
        factory=runtime._store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("openapi-futures-e2e", run_runner, close_runner_and_client),),
    )
    await host.start()
    try:
        for _ in range(200):
            if collector.last_persisted_sequence == 1:
                break
            await asyncio.sleep(0.005)
        assert runner.state == "RUNNING"
        assert collector.source_identity == source_identity
        assert collector.last_persisted_sequence == 1
        assert client.calls[0][0] == 0
        assert runtime.writer._store is runtime.store

        row = runtime.store.connection.execute(
            "SELECT session_id, collector_id, collector_sequence, source_channel, capture_type "
            "FROM raw_capture WHERE collector_id=?",
            (collector_id,),
        ).fetchone()
        assert row is not None
        assert row["session_id"] == "host-openapi-e2e-session"
        assert row["collector_sequence"] == 1
        assert row["source_channel"] == "KIWOOM_OPENAPI_PLUS"
        assert row["capture_type"] == "RAW_REALTIME_EVENT"
        assert runtime.store.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector_id
        ) == 1
    finally:
        await host.stop(notes="synthetic Host-to-Writer durable cursor integration")

    assert runner.state == "CANCELLED"
    assert client.closed is True
    assert host.state == "CLOSED"

    class ResumeOnlyAdapterClient:
        async def events_after(self, after_sequence, *, limit):
            raise AssertionError("resume test must verify Runtime cursor injection before polling")

        async def aclose(self):
            return None

    collector2 = OpenApiFuturesCollector(
        client=ResumeOnlyAdapterClient(),
        storage_submitter=lambda *_args, **_kwargs: None,
        session_id="host-openapi-e2e-next-session",
        collector_id=collector_id,
    )
    runtime2 = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path=schema_path,
            realtime_root=tmp_path / "raw-next",
            session_id="host-openapi-e2e-next-session",
            gateway_version="0.2-test",
            config_hash="host-openapi-e2e-next",
            host_instance_id="pytest-host-e2e-next",
            schema_version="0.2",
            openapi_source_identity=source_identity,
            sequence_range_size=4,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector2,)),
    )
    # Synthetic-only activation handle for the second disposable Runtime.
    # Its existing DB is a test fixture; this capability is only a structural
    # test token and does not authorize any operational or production target.
    activation2 = StorageActivationEvidence(
        approval_id="synthetic-test-approval-next",
        storage_target_id="synthetic-test-target-next",
        volume_identity="SYNTHETIC-TEST-VOLUME",
        db_creation_authorization_id="synthetic-test-db-create-next",
        store_factory_capability_id="synthetic-test-store-capability-next",
    )
    capability_target2 = StorageTargetPaths(
        environment="VALIDATION",
        canonical_root=str(tmp_path),
        database_path=str(db_path),
        realtime_root=str(tmp_path / "raw-next"),
        volume_identity="SYNTHETIC-TEST-VOLUME",
        database_exists=False,
        realtime_root_exists=False,
        state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
        validation_marker="storage-path-policy-v1",
    )
    capability2 = AuthorizedStoreFactoryCapability(
        capability_id=activation2.store_factory_capability_id,
        target=capability_target2,
        target_id=activation2.storage_target_id,
        evidence=activation2,
        factory=runtime2._store_factory,
    )
    runtime2.bind_store_factory_capability(capability2)
    await runtime2.start()
    try:
        assert collector2.session_id == "host-openapi-e2e-next-session"
        assert collector2.after_sequence == 1
        assert collector2.last_persisted_sequence == 1
    finally:
        await runtime2.stop(notes="synthetic Host-to-Writer resume verification")

    check = SQLiteStore.open(db_path)
    try:
        assert check.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector_id
        ) == 1
        count = check.connection.execute(
            "SELECT COUNT(*) FROM raw_capture WHERE collector_id=?", (collector_id,)
        ).fetchone()[0]
        assert count == 1
    finally:
        check.close()



@pytest.mark.asyncio
async def test_host_waits_for_explicit_runner_readiness_before_reporting_ready(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-ready-handshake"))
    ready = asyncio.Event()
    release = asyncio.Event()

    async def runner():
        await ready.wait()
        await release.wait()

    async def wait_ready():
        await ready.wait()

    async def close():
        release.set()

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("handshake", runner, close, wait_ready),),
    )
    start_task = asyncio.create_task(host.start())
    for _ in range(100):
        if host.state == "RUNNERS_STARTING":
            break
        await asyncio.sleep(0)

    assert host.state == "RUNNERS_STARTING"
    assert host.health_snapshot["readiness"] == "STARTING"
    assert not host.health_snapshot["healthy"]
    with pytest.raises(StorageError, match="not accepting operations"):
        await host.run_operation(lambda: asyncio.sleep(0))

    ready.set()
    await start_task
    assert host.state == "RUNNING"
    assert host.health_snapshot["readiness"] == "READY"
    assert host.health_snapshot["runner_readiness"] == {"handshake": True}
    assert host.health_snapshot["healthy"]

    await host.stop()
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_host_immediate_runner_failure_rolls_back_before_ready(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-ready-fail"))
    closed = []

    async def runner():
        raise RuntimeError("synthetic runner failed before ready")

    async def wait_ready():
        await asyncio.Event().wait()

    async def close():
        closed.append(True)

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("fail-fast", runner, close, wait_ready),),
    )
    with pytest.raises(StorageError, match="exited before readiness"):
        await host.start()

    assert host.state == "FAILED"
    assert runtime.state == "CLOSED"
    assert closed == [True]
    assert host.health_snapshot["readiness"] == "FAILED"
    assert not host.health_snapshot["healthy"]


@pytest.mark.asyncio
async def test_host_runner_readiness_timeout_rolls_back(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-ready-timeout"))
    closed = []
    stop = asyncio.Event()

    async def runner():
        await stop.wait()

    async def wait_ready():
        await asyncio.Event().wait()

    async def close():
        stop.set()
        closed.append(True)

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("never-ready", runner, close, wait_ready),),
    )
    host._runner_startup_timeout_sec = 0.02

    with pytest.raises(StorageError, match="readiness timed out"):
        await host.start()

    assert host.state == "FAILED"
    assert runtime.state == "CLOSED"
    assert closed == [True]


@pytest.mark.asyncio
async def test_host_runner_crash_after_ready_closes_operation_gate(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, "host-runner-post-ready-crash"))
    ready = asyncio.Event()
    fail = asyncio.Event()
    closed = []

    async def runner():
        ready.set()
        await fail.wait()
        raise RuntimeError("synthetic runner crashed after ready")

    async def wait_ready():
        await ready.wait()

    async def close():
        closed.append(True)

    host = StorageIngestionHost(
        runtime,
        runners=(StorageRunnerBinding("crash-after-ready", runner, close, wait_ready),),
    )
    await host.start()
    assert host.health_snapshot["readiness"] == "READY"

    fail.set()
    for _ in range(100):
        if host.state == "FAILED":
            break
        await asyncio.sleep(0)

    assert host.state == "FAILED"
    assert not host.health_snapshot["healthy"]
    with pytest.raises(StorageError, match="not accepting operations"):
        await host.run_operation(lambda: asyncio.sleep(0))

    with pytest.raises(StorageError, match="shutdown failed"):
        await host.stop()
    assert runtime.state == "CLOSED"
    assert closed == [True]
