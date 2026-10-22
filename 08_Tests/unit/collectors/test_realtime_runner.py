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



def _orderbook_frame():
    return {
        "trnm": "REAL",
        "data": [{
            "type": "0D",
            "item": "005930",
            "values": {"21": "100001"},
        }],
    }


def _subscription():
    return RealtimeSubscription(
        subscription_id="bounded-shadow",
        symbols=("005930",),
        source_endpoints=("0D",),
        group_no="7",
        refresh="1",
    )


@pytest.mark.asyncio
async def test_bounded_probe_requires_reg_ack_and_confirms_remove_ack() -> None:
    async def submit(capture):
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    transport = FakeRealtimeTransport()
    transport.enqueue({"trnm": "REG", "return_code": 0})
    transport.enqueue(_orderbook_frame())
    transport.enqueue({"trnm": "REMOVE", "return_code": 0})
    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=BaseRealtimeCollector(
            collector_id="bounded-rt",
            session_id="bounded-session",
            storage_submitter=submit,
        ),
        token_provider=_token,
        max_reconnect_attempts=0,
    )

    processed = await runner.run(
        subscription=_subscription(),
        max_frames=1,
        require_registration_ack=True,
    )
    cleanup_ok = await runner.close(
        subscription=_subscription(),
        require_remove_ack=True,
        cleanup_timeout_sec=0.1,
    )

    assert processed == 1
    assert cleanup_ok is True
    assert [packet["trnm"] for packet in transport.sent] == ["REG", "REMOVE"]
    assert transport.is_connected is False


@pytest.mark.asyncio
async def test_bounded_probe_stops_on_failed_reg_ack_but_still_removes() -> None:
    async def submit(capture):
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    transport = FakeRealtimeTransport()
    transport.enqueue({"trnm": "REG", "return_code": 1})
    transport.enqueue({"trnm": "REMOVE", "return_code": 0})
    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=BaseRealtimeCollector(
            collector_id="bounded-rt",
            session_id="bounded-session",
            storage_submitter=submit,
        ),
        token_provider=_token,
        max_reconnect_attempts=0,
    )

    with pytest.raises(RuntimeError, match="REG acknowledgement failed"):
        await runner.run(
            subscription=_subscription(),
            max_frames=1,
            require_registration_ack=True,
        )
    cleanup_ok = await runner.close(
        subscription=_subscription(),
        require_remove_ack=True,
        cleanup_timeout_sec=0.1,
    )

    assert cleanup_ok is True
    assert [packet["trnm"] for packet in transport.sent] == ["REG", "REMOVE"]
    assert transport.is_connected is False


@pytest.mark.asyncio
async def test_bounded_probe_fails_if_remove_ack_is_missing() -> None:
    async def submit(capture):
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    transport = FakeRealtimeTransport()
    transport.enqueue({"trnm": "REG", "return_code": 0})
    transport.enqueue(_orderbook_frame())
    runner = RealtimeSubscriptionRunner(
        transport=transport,
        collector=BaseRealtimeCollector(
            collector_id="bounded-rt",
            session_id="bounded-session",
            storage_submitter=submit,
        ),
        token_provider=_token,
        max_reconnect_attempts=0,
    )

    await runner.run(
        subscription=_subscription(),
        max_frames=1,
        require_registration_ack=True,
    )
    cleanup_ok = await runner.close(
        subscription=_subscription(),
        require_remove_ack=True,
        cleanup_timeout_sec=0.01,
    )

    assert cleanup_ok is False
    assert [packet["trnm"] for packet in transport.sent] == ["REG", "REMOVE"]
    assert transport.is_connected is False
