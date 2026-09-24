from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.errors import TransportUnavailable
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport


async def _token():
    return "token"


@pytest.mark.asyncio
async def test_runner_connects_subscribes_and_processes_bounded_frames() -> None:
    captures = []

    async def submit(capture):
        captures.append(capture)
        return StorageAck("PERSISTED", capture.capture_id, len(captures), "TEST")

    collector = BaseRealtimeCollector(
        collector_id="rt",
        session_id="s",
        storage_submitter=submit,
    )
    transport = FakeRealtimeTransport()
    transport.enqueue(
        {
            "trnm": "REAL",
            "data": [{
                "type": "0B",
                "item": "005930",
                "values": {"20": "100001", "15": "+1"},
            }],
        },
        received_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
    )

    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=collector,
        token_provider=_token,
    )
    subscription = RealtimeSubscription(
        subscription_id="sub",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    processed = await runner.run(subscription=subscription, max_frames=1)
    assert processed == 1
    assert len(captures) == 1
    assert transport.connect_calls[0]["access_token"] == "<redacted>"
    assert transport.sent[0]["trnm"] == "REG"
    assert runner.tracker.snapshot().state == "HEALTHY"


@pytest.mark.asyncio
async def test_runner_reconnects_and_marks_reset_required() -> None:
    captures = []

    async def submit(capture):
        captures.append(capture)
        return StorageAck("PERSISTED", capture.capture_id, len(captures), "TEST")

    collector = BaseRealtimeCollector(
        collector_id="rt",
        session_id="s",
        storage_submitter=submit,
    )
    transport = FakeRealtimeTransport()
    transport.enqueue_error(TransportUnavailable("boom"))
    transport.enqueue(
        {
            "trnm": "REAL",
            "data": [{
                "type": "0B",
                "item": "005930",
                "values": {"20": "100002", "15": "+2"},
            }],
        },
        received_at=datetime(2026, 9, 24, 1, 0, 1, tzinfo=timezone.utc),
    )

    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=collector,
        token_provider=_token,
        max_reconnect_attempts=1,
    )
    subscription = RealtimeSubscription(
        subscription_id="sub",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    processed = await runner.run(subscription=subscription, max_frames=1)
    assert processed == 1
    snap = runner.tracker.snapshot()
    assert snap.reconnect_count == 1
    assert snap.connection_epoch == 2
    assert snap.continuity_status == "RESET_REQUIRED"


@pytest.mark.asyncio
async def test_runner_does_not_count_control_frames_toward_real_limit() -> None:
    captures = []

    async def submit(capture):
        captures.append(capture)
        return StorageAck("PERSISTED", capture.capture_id, len(captures), "TEST")

    collector = BaseRealtimeCollector(
        collector_id="rt",
        session_id="s",
        storage_submitter=submit,
    )
    transport = FakeRealtimeTransport()
    transport.enqueue(
        {"trnm": "REG", "return_code": 0},
        received_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
    )
    transport.enqueue(
        {
            "trnm": "REAL",
            "data": [{
                "type": "0B",
                "item": "005930",
                "values": {"20": "100001", "15": "+1"},
            }],
        },
        received_at=datetime(2026, 9, 24, 1, 0, 1, tzinfo=timezone.utc),
    )

    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=collector,
        token_provider=_token,
    )
    subscription = RealtimeSubscription(
        subscription_id="sub",
        symbols=("005930",),
        source_endpoints=("0B",),
    )
    processed = await runner.run(subscription=subscription, max_frames=1)
    assert processed == 1
    assert len(captures) == 1
