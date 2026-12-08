from __future__ import annotations

import asyncio

import pytest

from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    ProcessIdentity,
    ProcessOwnerRecord,
    StorageHostSupervisor,
    StorageSupervisorError,
    SupervisorState,
)


class FakeOwnerStore:
    def __init__(self, record=None, *, create_allowed=True):
        self.record = record
        self.create_allowed = create_allowed
        self.create_calls = 0
        self.remove_calls = 0

    async def read(self):
        return self.record

    async def create_exclusive(self, record):
        self.create_calls += 1
        if not self.create_allowed or self.record is not None:
            return False
        self.record = record
        return True

    async def remove_if_matches(self, record):
        self.remove_calls += 1
        if self.record != record:
            return False
        self.record = None
        return True


class FakeProcessBackend:
    parent_crash_containment_proven = True  # synthetic backend only

    def __init__(self):
        self.identity = ProcessIdentity(
            pid=4123,
            creation_time_ns=123456789,
            executable=r"D:\Gateway\StorageHost.exe",
            command_fingerprint="sha256:synthetic-child-command",
        )
        self.running = False
        self.launch_calls = 0
        self.inspect_calls = 0
        self.terminate_calls = 0
        self.exit_event = asyncio.Event()

    async def launch(self):
        self.launch_calls += 1
        self.running = True
        return self.identity

    async def inspect(self, pid):
        self.inspect_calls += 1
        if self.running and pid == self.identity.pid:
            return self.identity
        return None

    async def wait_exit(self, identity, timeout_sec):
        if not self.running:
            return True
        try:
            await asyncio.wait_for(self.exit_event.wait(), timeout=timeout_sec)
            return True
        except TimeoutError:
            return False

    async def terminate(self, identity):
        self.terminate_calls += 1
        if identity == self.identity:
            self.running = False
            self.exit_event.set()


class FakeHost:
    def __init__(self, *, ready=True):
        self.ready = ready
        self.wait_ready_calls = 0
        self.stop_calls = 0

    async def wait_ready(self, timeout_sec):
        self.wait_ready_calls += 1
        if not self.ready:
            raise TimeoutError("synthetic host readiness timeout")

    async def wait_failed(self, timeout_sec):
        return False

    async def stop(self):
        self.stop_calls += 1


def _supervisor(backend=None, owner=None, host=None):
    return StorageHostSupervisor(
        backend=backend or FakeProcessBackend(),
        owner_store=owner or FakeOwnerStore(),
        host=host or FakeHost(),
        instance_id="synthetic-storage-host",
        expected_executable=r"D:\Gateway\StorageHost.exe",
        expected_command_fingerprint="sha256:synthetic-child-command",
        startup_timeout_sec=0.1,
        shutdown_timeout_sec=0.1,
    )


@pytest.mark.asyncio
async def test_supervisor_construction_is_inert():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    host = FakeHost()
    supervisor = _supervisor(backend, owner, host)

    assert supervisor.state is SupervisorState.NEW
    assert backend.launch_calls == 0
    assert owner.create_calls == 0
    assert host.wait_ready_calls == 0


@pytest.mark.asyncio
async def test_supervisor_fails_closed_before_any_io_when_launch_containment_is_unproven():
    backend = FakeProcessBackend()
    backend.parent_crash_containment_proven = False
    owner = FakeOwnerStore()
    host = FakeHost()
    supervisor = _supervisor(backend, owner, host)

    with pytest.raises(StorageSupervisorError, match="parent-crash containment is unproven"):
        await supervisor.start()

    assert supervisor.state is SupervisorState.FAILED
    assert supervisor.failure_reason == "LaunchContainmentUnproven"
    assert backend.launch_calls == 0
    assert owner.create_calls == 0
    assert host.wait_ready_calls == 0


@pytest.mark.asyncio
async def test_supervisor_start_requires_atomic_owner_record_and_host_readiness():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    host = FakeHost()
    supervisor = _supervisor(backend, owner, host)

    await supervisor.start()

    assert supervisor.state is SupervisorState.READY
    assert supervisor.health_snapshot["ready"] is True
    assert supervisor.health_snapshot["process_owned"] is True
    assert owner.record == ProcessOwnerRecord("1", "synthetic-storage-host", backend.identity)
    assert owner.create_calls == 1
    assert host.wait_ready_calls == 1

    await supervisor.stop()
    assert supervisor.state is SupervisorState.CLOSED
    assert backend.terminate_calls == 1
    assert owner.record is None
    assert host.stop_calls == 1


@pytest.mark.asyncio
async def test_supervisor_rejects_existing_live_owner_without_launching():
    backend = FakeProcessBackend()
    backend.running = True
    record = ProcessOwnerRecord("1", "other-owner", backend.identity)
    owner = FakeOwnerStore(record)
    supervisor = _supervisor(backend, owner)

    with pytest.raises(StorageSupervisorError, match="already owned"):
        await supervisor.start()

    assert backend.launch_calls == 0
    assert backend.terminate_calls == 0
    assert owner.record == record


@pytest.mark.asyncio
async def test_supervisor_refuses_stale_or_reused_pid_record_without_cleanup():
    backend = FakeProcessBackend()
    original = backend.identity
    reused = ProcessIdentity(
        pid=original.pid, creation_time_ns=original.creation_time_ns + 1,
        executable=r"D:\Other\Other.exe",
        command_fingerprint="sha256:other",
    )

    class ReusedPidBackend(FakeProcessBackend):
        async def inspect(self, pid):
            self.inspect_calls += 1
            return reused

    owner = FakeOwnerStore(ProcessOwnerRecord("1", "stale-owner", original))
    backend = ReusedPidBackend()
    supervisor = _supervisor(backend, owner)

    with pytest.raises(StorageSupervisorError, match="stale or process identity changed"):
        await supervisor.start()

    assert backend.launch_calls == 0
    assert backend.terminate_calls == 0
    assert owner.record.identity == original
    assert owner.remove_calls == 0


@pytest.mark.asyncio
async def test_supervisor_rejects_atomic_duplicate_owner_record_race():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore(create_allowed=False)
    supervisor = _supervisor(backend, owner)

    with pytest.raises(StorageSupervisorError, match="duplicate"):
        await supervisor.start()

    assert backend.launch_calls == 1
    assert backend.terminate_calls == 1
    assert owner.record is None


@pytest.mark.asyncio
async def test_supervisor_rolls_back_child_when_host_never_becomes_ready():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    host = FakeHost(ready=False)
    supervisor = _supervisor(backend, owner, host)

    with pytest.raises(TimeoutError, match="readiness timeout"):
        await supervisor.start()

    assert supervisor.state is SupervisorState.FAILED
    assert backend.terminate_calls == 1
    assert backend.running is False
    assert owner.record is None
    assert host.stop_calls == 1


@pytest.mark.asyncio
async def test_supervisor_refuses_pid_reuse_during_stop():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    supervisor = _supervisor(backend, owner)
    await supervisor.start()

    observed_identity = ProcessIdentity(
        pid=backend.identity.pid,
        creation_time_ns=backend.identity.creation_time_ns + 1,
        executable=backend.identity.executable,
        command_fingerprint=backend.identity.command_fingerprint,
    )
    original_inspect = backend.inspect

    async def reused(pid):
        result = await original_inspect(pid)
        return observed_identity if result else None

    backend.inspect = reused  # type: ignore[method-assign]

    with pytest.raises(StorageSupervisorError, match="shutdown failed"):
        await supervisor.stop()

    assert backend.terminate_calls == 0
    assert supervisor.state is SupervisorState.FAILED


@pytest.mark.asyncio
async def test_supervisor_child_exit_is_reported_and_host_is_stopped():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    host = FakeHost()
    supervisor = _supervisor(backend, owner, host)
    await supervisor.start()

    backend.running = False
    backend.exit_event.set()
    for _ in range(100):
        if supervisor.state is SupervisorState.FAILED:
            break
        await asyncio.sleep(0)

    assert supervisor.state is SupervisorState.FAILED
    assert supervisor.failure_reason == "child_process_exited"
    assert host.stop_calls == 1

    with pytest.raises(StorageSupervisorError, match="shutdown failed"):
        await supervisor.stop()
    assert supervisor.state is SupervisorState.FAILED


@pytest.mark.asyncio
async def test_supervisor_retains_owner_record_when_backend_cannot_confirm_job_exit():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    supervisor = _supervisor(backend, owner)
    await supervisor.start()
    record = owner.record

    # The terminate request is accepted, but the backend never confirms that
    # the direct child and all Job descendants have exited.
    async def unresolved_wait(identity, timeout_sec):
        return False

    backend.wait_exit = unresolved_wait  # type: ignore[method-assign]

    with pytest.raises(StorageSupervisorError, match="shutdown failed"):
        await supervisor.stop()

    assert supervisor.state is SupervisorState.FAILED
    assert owner.record == record
    assert owner.remove_calls == 0
    assert supervisor._owner_record == record
    assert supervisor._identity == backend.identity


@pytest.mark.asyncio
async def test_supervisor_startup_rollback_retains_owner_record_when_job_exit_is_unconfirmed():
    backend = FakeProcessBackend()
    owner = FakeOwnerStore()
    host = FakeHost(ready=False)
    supervisor = _supervisor(backend, owner, host)

    async def unresolved_wait(identity, timeout_sec):
        return False

    backend.wait_exit = unresolved_wait  # type: ignore[method-assign]

    with pytest.raises(StorageSupervisorError, match="supervisor startup failed .*rollback failed"):
        await supervisor.start()

    assert supervisor.state is SupervisorState.FAILED
    assert owner.record is not None
    assert owner.remove_calls == 0
    assert supervisor._owner_record == owner.record
    assert supervisor._identity == backend.identity

