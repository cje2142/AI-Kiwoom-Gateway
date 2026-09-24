import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.capture.realtime_raw_builder import (
    RealtimeRawCaptureBuilder,
)
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import (
    get_realtime_endpoint,
)
from ai_kiwoom_gateway.storage.realtime_segment import (
    RealtimeNdjsonSegmentWriter,
)


def _capture():
    return RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="s",
        collector_id="c",
        collector_sequence=1,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "name": "주식체결",
            "item": "005930",
            "values": {"20": "100001", "15": "+2"},
        },
        received_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
    )


def test_ndjson_segment_is_append_only_and_keeps_store_sequence(tmp_path) -> None:
    writer = RealtimeNdjsonSegmentWriter(
        root=tmp_path,
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
    )
    first = writer.append(_capture(), store_sequence=11)
    second = writer.append(_capture(), store_sequence=12)

    assert first.line_number == 1
    assert second.line_number == 2
    assert first.event_sha256
    lines = writer.path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2

    one = json.loads(lines[0])
    two = json.loads(lines[1])
    assert one["store_sequence"] == 11
    assert two["store_sequence"] == 12
    assert one["source_endpoint"] == "0B"
    assert json.loads(one["payload_raw_utf8"])["values"]["15"] == "+2"
