from __future__ import annotations

import json

import httpx
import pytest

from ai_kiwoom_gateway.observability.runtime_metrics import RuntimeMetricsRecorder
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.transport.models import TransportRequest


def test_runtime_metrics_defaults_make_no_retry_policy_explicit() -> None:
    metrics = RuntimeMetricsRecorder()
    snap = metrics.snapshot()

    assert snap["scope"] == "INTERNAL_RUNTIME_ONLY"
    assert snap["rest"]["retry_count"] == 0
    assert snap["rest"]["backoff_count"] == 0
    assert snap["rest"]["retry_policy"] == "NONE_V0_1"
    assert snap["rest"]["error_scope"] == "HTTP_TRANSPORT_ONLY"


def test_runtime_metrics_persist_sanitized_process_snapshot(tmp_path) -> None:
    metrics = RuntimeMetricsRecorder(tmp_path)
    metrics.record_rest_failure("TransportTimeout")
    metrics.record_sqlite_write_failure("IntegrityError")
    metrics.record_storage_pipeline_failure("StorageError")

    files = list(tmp_path.glob("process_*.json"))
    assert len(files) == 1
    payload = json.loads(files[0].read_text(encoding="utf-8"))

    assert payload["rest"]["failure_count"] == 1
    assert payload["rest"]["consecutive_error_count"] == 1
    assert payload["sqlite"]["write_failure_count"] == 1
    assert payload["storage_pipeline"]["failure_count"] == 1
    encoded = files[0].read_text(encoding="utf-8").lower()
    for forbidden in ("authorization", "app_secret", "password", "account_number"):
        assert forbidden not in encoded


@pytest.mark.asyncio
async def test_http_transport_updates_failure_and_recovery_counters() -> None:
    statuses = iter((503, 200))

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(next(statuses), content=b"{}")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    metrics = RuntimeMetricsRecorder()
    transport = HttpxRestTransport(client, metrics=metrics)
    request = TransportRequest("req", "GET", "https://example.test")
    first = await transport.request(request)
    failed = metrics.snapshot()
    second = await transport.request(request)
    recovered = metrics.snapshot()

    assert first.http_status == 503
    assert failed["rest"]["failure_count"] == 1
    assert failed["rest"]["consecutive_error_count"] == 1
    assert failed["rest"]["last_error_code"] == "HTTP_STATUS_503"

    assert second.http_status == 200
    assert recovered["rest"]["request_count"] == 2
    assert recovered["rest"]["success_count"] == 1
    assert recovered["rest"]["failure_count"] == 1
    assert recovered["rest"]["consecutive_error_count"] == 0
    assert recovered["rest"]["retry_count"] == 0
    assert recovered["rest"]["backoff_count"] == 0
    await client.aclose()



def test_runtime_metrics_retries_transient_replace_lock(tmp_path, monkeypatch) -> None:
    import ai_kiwoom_gateway.observability.runtime_metrics as runtime_metrics_module

    metrics = RuntimeMetricsRecorder(tmp_path)
    original_replace = runtime_metrics_module.os.replace
    calls = {"count": 0}

    def flaky_replace(src, dst):
        calls["count"] += 1
        if calls["count"] <= 2:
            raise PermissionError(5, "simulated Windows sharing violation")
        return original_replace(src, dst)

    monkeypatch.setattr(runtime_metrics_module.os, "replace", flaky_replace)
    monkeypatch.setattr(runtime_metrics_module.time, "sleep", lambda _: None)

    metrics.record_rest_success(200)
    snap = metrics.snapshot()

    assert snap["rest"]["success_count"] == 1
    assert snap["metrics_persistence"]["snapshot_success_count"] == 1
    assert snap["metrics_persistence"]["snapshot_failure_count"] == 0
    assert snap["metrics_persistence"]["replace_retry_count"] == 2
    assert snap["metrics_persistence"]["last_error_code"] is None
    files = list(tmp_path.glob("process_*.json"))
    assert len(files) == 1
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    assert payload["metrics_persistence"]["replace_retry_count"] == 2
    assert not list(tmp_path.glob("*.tmp"))


def test_runtime_metrics_persistence_failure_is_best_effort(tmp_path, monkeypatch) -> None:
    import ai_kiwoom_gateway.observability.runtime_metrics as runtime_metrics_module

    metrics = RuntimeMetricsRecorder(tmp_path)
    original_replace = runtime_metrics_module.os.replace

    def always_fail_replace(src, dst):
        raise PermissionError(5, "simulated persistent Windows sharing violation")

    monkeypatch.setattr(runtime_metrics_module.os, "replace", always_fail_replace)
    monkeypatch.setattr(runtime_metrics_module.time, "sleep", lambda _: None)

    metrics.record_rest_success(200)
    failed = metrics.snapshot()
    assert failed["rest"]["success_count"] == 1
    assert failed["metrics_persistence"]["snapshot_failure_count"] == 1
    assert failed["metrics_persistence"]["replace_retry_count"] == 4
    assert failed["metrics_persistence"]["last_error_code"].startswith("PermissionError")
    assert not list(tmp_path.glob("*.tmp"))

    monkeypatch.setattr(runtime_metrics_module.os, "replace", original_replace)
    metrics.record_rest_success(201)
    recovered = metrics.snapshot()
    assert recovered["rest"]["success_count"] == 2
    assert recovered["metrics_persistence"]["snapshot_success_count"] == 1
    assert recovered["metrics_persistence"]["snapshot_failure_count"] == 1
    assert recovered["metrics_persistence"]["consecutive_failure_count"] == 0
    assert recovered["metrics_persistence"]["last_error_code"] is None
