from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import (
    RealtimeFrame,
    RealtimeSubscription,
)
from ai_kiwoom_gateway.storage.models import StorageAck


@pytest.mark.asyncio
async def test_real_frame_fans_out_native_entries_without_strategy_logic() -> None:
    captures = []

    async def submit(capture):
        captures.append(capture)
        return StorageAck(
            status="PERSISTED",
            capture_id=capture.capture_id,
            store_sequence=len(captures),
            storage_location="TEST",
        )

    collector = BaseRealtimeCollector(
        collector_id="rt",
        session_id="s",
        storage_submitter=submit,
    )
    subscription = RealtimeSubscription(
        subscription_id="sub",
        symbols=("005930",),
        source_endpoints=("0B", "0D"),
    )
    frame = RealtimeFrame(
        payload={
            "trnm": "REAL",
            "data": [
                {
                    "type": "0B",
                    "name": "주식체결",
                    "item": "005930",
                    "values": {"20": "100001", "15": "+2"},
                },
                {
                    "type": "0D",
                    "name": "주식호가잔량",
                    "item": "005930",
                    "values": {"21": "100001", "41": "+70000"},
                },
            ],
        },
        received_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
        raw_bytes=b'{"trnm":"REAL"}',
    )

    acks = await collector.process_frame(frame, subscription=subscription)

    assert len(acks) == 2
    assert [c.source_endpoint for c in captures] == ["0B", "0D"]
    assert [c.collector_sequence for c in captures] == [1, 2]
    assert captures[0].metadata["frame_payload_sha256"] is not None


@pytest.mark.asyncio
async def test_ignores_unsubscribed_symbol_and_control_frames() -> None:
    captures = []

    async def submit(capture):
        captures.append(capture)
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    collector = BaseRealtimeCollector(
        collector_id="rt",
        session_id="s",
        storage_submitter=submit,
    )
    subscription = RealtimeSubscription(
        subscription_id="sub",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    control = RealtimeFrame(
        payload={"trnm": "REG", "return_code": 0},
        received_at=datetime.now(timezone.utc),
    )
    assert await collector.process_frame(control, subscription=subscription) == []

    other = RealtimeFrame(
        payload={
            "trnm": "REAL",
            "data": [
                {
                    "type": "0B",
                    "item": "000660",
                    "values": {"20": "100000"},
                }
            ],
        },
        received_at=datetime.now(timezone.utc),
    )
    assert await collector.process_frame(other, subscription=subscription) == []
    assert captures == []
