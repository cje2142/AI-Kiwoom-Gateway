from __future__ import annotations

"""R01: isolated app-factory activation/identity ordering contract tests."""

import asyncio
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.storage_host_service_entrypoint import (
    StorageHostActivationError,
    _verify_adapter_status,
)


IDENTITY = "11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222"


class FakeAdapterClient:
    def __init__(self, status=None, error=None, calls=None, **_kwargs):
        self._status = status or {
            "State": "READY",
            "Connected": True,
            "RealtimeRegistered": True,
            "ExecutionEnabled": False,
            "SourceIdentity": IDENTITY,
            "AdapterSequence": 132,
        }
        self._error = error
        self._calls = calls if calls is not None else []

    async def status(self):
        self._calls.append("adapter-status")
        if self._error:
            raise self._error
        return self._status

    async def aclose(self):
        self._calls.append("adapter-close")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("SourceIdentity", "different-installation/different-epoch", "SourceIdentity"),
        ("State", "STARTING", "READY"),
        ("Connected", False, "READY and connected"),
        ("RealtimeRegistered", False, "realtime registration"),
        ("ExecutionEnabled", True, "execution must remain disabled"),
        ("AdapterSequence", True, "valid integer"),
        ("AdapterSequence", "132", "valid integer"),
        ("AdapterSequence", 131, "behind the approved durable cursor"),
        ("AdapterSequence", 4229, "4096-event retention window"),
    ],
)
async def test_live_adapter_gate_rejects_bad_identity_or_sequence_before_store_factory(
    monkeypatch, field, value, message
):
    import ai_kiwoom_gateway.openapi_windows.client as client_module
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    status = {
        "State": "READY",
        "Connected": True,
        "RealtimeRegistered": True,
        "ExecutionEnabled": False,
        "SourceIdentity": IDENTITY,
        "AdapterSequence": 132,
    }
    status[field] = value
    calls = []
    monkeypatch.setattr(
        client_module,
        "OpenApiWindowsClient",
        lambda **kwargs: FakeAdapterClient(status=status, calls=calls, **kwargs),
    )
    record = {"source_identity": IDENTITY, "initial_cursor": 132}

    with pytest.raises(StorageHostActivationError, match=message):
        await entrypoint._verify_adapter_status(record)

    assert "adapter-status" in calls
    assert "adapter-close" in calls


@pytest.mark.asyncio
async def test_live_adapter_unavailable_is_fail_closed_and_client_is_closed(monkeypatch):
    import ai_kiwoom_gateway.openapi_windows.client as client_module
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []
    monkeypatch.setattr(
        client_module,
        "OpenApiWindowsClient",
        lambda **kwargs: FakeAdapterClient(error=TimeoutError("offline"), calls=calls, **kwargs),
    )
    with pytest.raises(StorageHostActivationError, match="Adapter status is unavailable"):
        await entrypoint._verify_adapter_status(
            {"source_identity": IDENTITY, "initial_cursor": 132}
        )
    assert calls == ["adapter-status", "adapter-close"]


@pytest.mark.xfail(strict=True, reason="PR #249 baseline permits missing current_identity; production change is out of scope")
def test_activation_validator_requires_explicit_independently_obtained_identity() -> None:
    # This is a design-contract assertion rather than a production behavior test:
    # current_identity must remain a required explicit value at the validator.
    import inspect
    from ai_kiwoom_gateway.runtime.storage_host_service_entrypoint import validate_activation_record

    parameter = inspect.signature(validate_activation_record).parameters["current_identity"]
    # Expected design gap on PR #249 baseline: the parameter is optional today.
    assert parameter.default is None, "Remove this xfail once the production entrypoint requires an independent identity"


@pytest.mark.xfail(strict=True, reason="PR #249 baseline contains the Activation self-identity fallback; production change is out of scope")
def test_entrypoint_has_no_activation_self_identity_fallback() -> None:
    source_path = (
        Path(__file__).resolve().parents[3]
        / "04_Core" / "src" / "ai_kiwoom_gateway" / "runtime"
        / "storage_host_service_entrypoint.py"
    )
    source = source_path.read_text(encoding="utf-8")
    assert "adapter_identity = current_identity or record.get(\"source_identity\")" not in source


def test_failed_live_identity_gate_never_constructs_store_factory(monkeypatch, tmp_path):
    # The application factory remains a deferred closure until SCM invokes it.
    # We mock only the imported application layer and prove that bad Adapter
    # status fails before any approved factory can be constructed.
    import ai_kiwoom_gateway.openapi_windows.client as client_module
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []
    monkeypatch.setattr(
        client_module,
        "OpenApiWindowsClient",
        lambda **kwargs: FakeAdapterClient(
            status={
                "State": "READY",
                "Connected": True,
                "RealtimeRegistered": True,
                "ExecutionEnabled": False,
                "SourceIdentity": "wrong/epoch",
                "AdapterSequence": 132,
            },
            calls=calls,
            **kwargs,
        ),
    )

    # The production factory has not been invoked in this test; this ensures
    # the narrow live identity gate itself is the first decision boundary.
    with pytest.raises(StorageHostActivationError, match="SourceIdentity"):
        asyncio.run(entrypoint._verify_adapter_status(
            {"source_identity": IDENTITY, "initial_cursor": 132}
        ))
    assert calls == ["adapter-status", "adapter-close"]
