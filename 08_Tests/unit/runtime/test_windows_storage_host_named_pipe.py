from __future__ import annotations

import asyncio
import os

import pytest

from ai_kiwoom_gateway.runtime.storage_host_readiness_protocol import (
    ReadinessMessage,
    RESPONSE_TYPES,
)
from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    ProcessIdentity,
    StorageHostSupervisor,
    StorageSupervisorError,
    SupervisorState,
)
from ai_kiwoom_gateway.runtime.windows_storage_host_named_pipe import (
    NamedPipeError,
    NamedPipeHostReadiness,
    NativePipeServer,
)


class FakeConnection:
    def __init__(self, instance_id, statuses, *, stop_sequence=None):
        self.instance_id = instance_id
        self.statuses = list(statuses)
        self.stop_sequence = list(stop_sequence or [])
        self.closed = False
        self.requests = []

    async def request(self, message, *, timeout_sec, expected_types=None):
        self.requests.append(message.type)
        if message.type == "GET_STATUS":
            item = self.statuses.pop(0) if self.statuses else self.stop_sequence.pop(0)
        elif message.type == "STOP":
            item = self.stop_sequence.pop(0)
        else:
            raise AssertionError(message.type)
        assert message.instance_id == self.instance_id
        assert expected_types is None or item.type in expected_types
        return item

    async def read_terminal(self, *, instance_id, message_id, timeout_sec):
        item = self.stop_sequence.pop(0)
        assert item.instance_id == instance_id
        assert item.message_id == message_id
        return item

    async def close(self):
        self.closed = True


class FakeConnector:
    def __init__(self, connection):
        self.connection = connection
        self.calls = []

    async def connect(self, *, instance_id, expected_server_pid, timeout_sec):
        self.calls.append((instance_id, expected_server_pid))
        return self.connection


def response(instance_id, message_id, message_type, payload):
    return ReadinessMessage(1, instance_id, message_id, message_type, payload)


@pytest.mark.asyncio
async def test_named_pipe_host_readiness_accepts_only_same_instance_ready_healthy_status():
    instance = "host-test-1"
    connection = FakeConnection(
        instance,
        [
            response(instance, "parent-1", "STATUS", {
                "host_state": "STARTING", "readiness": "STARTING",
                "healthy": False, "runners": {"feed": "STARTING"},
            }),
            response(instance, "parent-2", "STATUS", {
                "host_state": "RUNNING", "readiness": "READY",
                "healthy": True, "runners": {"feed": "RUNNING"},
            }),
        ],
    )
    connector = FakeConnector(connection)
    readiness = NamedPipeHostReadiness(
        instance_id=instance, expected_server_pid=321, connector=connector,
        io_timeout_sec=0.1,
    )
    await readiness.wait_ready(0.5)
    assert connector.calls == [(instance, 321)]
    assert connection.requests == ["GET_STATUS", "GET_STATUS"]


@pytest.mark.asyncio
async def test_named_pipe_host_readiness_times_out_if_status_never_ready():
    instance = "host-test-2"
    connection = FakeConnection(instance, [
        response(instance, "parent-1", "STATUS", {
            "host_state": "STARTING", "readiness": "STARTING",
            "healthy": False, "runners": {},
        })
    ])
    readiness = NamedPipeHostReadiness(
        instance_id=instance, expected_server_pid=322,
        connector=FakeConnector(connection), io_timeout_sec=0.05,
    )
    with pytest.raises(TimeoutError, match="deadline"):
        await readiness.wait_ready(0.08)


@pytest.mark.asyncio
async def test_named_pipe_host_readiness_reports_failed_child():
    instance = "host-test-3"
    connection = FakeConnection(instance, [
        response(instance, "parent-1", "STATUS", {
            "host_state": "FAILED", "readiness": "FAILED",
            "healthy": False, "runners": {"feed": "FAILED"},
        })
    ])
    readiness = NamedPipeHostReadiness(
        instance_id=instance, expected_server_pid=323,
        connector=FakeConnector(connection), io_timeout_sec=0.05,
    )
    assert await readiness.wait_failed(0.2) is True


@pytest.mark.asyncio
async def test_named_pipe_host_readiness_stop_requires_accepted_then_closed():
    instance = "host-test-4"
    connection = FakeConnection(
        instance, [],
        stop_sequence=[
            response(instance, "parent-1", "STOP_ACCEPTED", {"host_state": "STOPPING"}),
            response(instance, "parent-1", "STOPPED", {"host_state": "CLOSED"}),
        ],
    )
    readiness = NamedPipeHostReadiness(
        instance_id=instance, expected_server_pid=324,
        connector=FakeConnector(connection), io_timeout_sec=0.1,
    )
    readiness._connection = connection
    await readiness.stop()
    assert connection.requests == ["STOP"]
    assert connection.closed is True


@pytest.mark.asyncio
async def test_named_pipe_host_readiness_rejects_failed_stop_confirmation():
    instance = "host-test-5"
    connection = FakeConnection(
        instance, [],
        stop_sequence=[
            response(instance, "parent-1", "STOP_ACCEPTED", {"host_state": "STOPPING"}),
            response(instance, "parent-1", "FAILED", {
                "host_state": "FAILED", "error_code": "STOP_FAILED",
            }),
        ],
    )
    readiness = NamedPipeHostReadiness(
        instance_id=instance, expected_server_pid=325,
        connector=FakeConnector(connection), io_timeout_sec=0.1,
    )
    readiness._connection = connection
    with pytest.raises(NamedPipeError, match="STOPPED"):
        await readiness.stop()
    assert connection.closed is False


def test_native_named_pipe_server_requires_windows_and_explicit_sddl():
    if os.name != "nt":
        with pytest.raises(NamedPipeError, match="requires Windows"):
            NativePipeServer(instance_id="test-host", sddl="D:(A;;GA;;;SY)")
        return
    with pytest.raises(ValueError, match="explicit bounded DACL SDDL"):
        NativePipeServer(instance_id="test-host", sddl="")


def test_native_named_pipe_server_rejects_unsafe_instance_identifier():
    if os.name != "nt":
        with pytest.raises(NamedPipeError):
            NativePipeServer(instance_id="../outside", sddl="D:(A;;GA;;;SY)")
    else:
        with pytest.raises(ValueError, match="unsupported characters"):
            NativePipeServer(instance_id="../outside", sddl="D:(A;;GA;;;SY)")


class FakeOwnerStore:
    def __init__(self):
        self.record = None

    async def read(self):
        return self.record

    async def create_exclusive(self, record):
        if self.record is not None:
            return False
        self.record = record
        return True

    async def remove_if_matches(self, record):
        if self.record != record:
            return False
        self.record = None
        return True


class FakeBackend:
    def __init__(self):
        self.identity = ProcessIdentity(4321, 12345, r"D:\\Host.exe", "sha256:cmd")
        self.running = False
        self.terminated = 0
        self.exited = asyncio.Event()

    async def launch(self):
        self.running = True
        return self.identity

    async def inspect(self, pid):
        return self.identity if self.running and pid == self.identity.pid else None

    async def wait_exit(self, identity, timeout_sec):
        if self.exited.is_set():
            return True
        try:
            await asyncio.wait_for(self.exited.wait(), timeout=max(timeout_sec, 0.001))
            return True
        except TimeoutError:
            return False

    async def terminate(self, identity):
        assert identity == self.identity
        self.terminated += 1
        self.running = False
        self.exited.set()


class GracefulHost:
    def __init__(self, backend):
        self.backend = backend

    async def wait_ready(self, timeout_sec):
        return None

    async def wait_failed(self, timeout_sec):
        return False

    async def stop(self):
        self.backend.running = False
        self.backend.exited.set()


@pytest.mark.asyncio
async def test_supervisor_uses_pipe_hostreadiness_and_does_not_force_terminate_after_graceful_stop():
    backend = FakeBackend()
    host = GracefulHost(backend)
    supervisor = StorageHostSupervisor(
        backend=backend,
        owner_store=FakeOwnerStore(),
        host=host,
        instance_id="host-test-6",
        expected_executable=r"D:\\Host.exe",
        expected_command_fingerprint="sha256:cmd",
        startup_timeout_sec=0.2,
        shutdown_timeout_sec=0.2,
    )
    await supervisor.start()
    assert supervisor.state is SupervisorState.READY
    await supervisor.stop()
    assert supervisor.state is SupervisorState.CLOSED
    assert backend.terminated == 0
