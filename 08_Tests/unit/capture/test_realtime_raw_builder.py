import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.capture.realtime_raw_builder import (
    RealtimeRawCaptureBuilder,
)
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import (
    get_realtime_endpoint,
)


def test_0b_builder_preserves_native_entry_and_time_fid() -> None:
    received = datetime(2026, 9, 24, 7, 0, tzinfo=timezone.utc)
    entry = {
        "type": "0B",
        "name": "주식체결",
        "item": "005930",
        "values": {"20": "165208", "10": "-20800", "15": "+82"},
    }
    capture = RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="s",
        collector_id="c",
        collector_sequence=1,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry=entry,
        received_at=received,
        frame_payload_sha256="a" * 64,
    )

    assert capture.source_endpoint == "0B"
    assert capture.transport == "WEBSOCKET"
    assert capture.capture_type == "RAW_REALTIME_EVENT"
    assert capture.capture_fidelity == "STRUCTURED_NATIVE"
    assert capture.source_time_raw == "165208"
    assert capture.source_time is None
    assert capture.source_time_quality == "MISSING"
    assert json.loads(capture.payload_raw.decode())["values"]["15"] == "+82"


def test_0d_builder_uses_quote_time_fid_21() -> None:
    entry = {
        "type": "0D",
        "name": "주식호가잔량",
        "item": "005930",
        "values": {"21": "165207", "41": "-20800", "61": "82"},
    }
    capture = RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="s",
        collector_id="c",
        collector_sequence=1,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0D"),
        entry=entry,
        received_at=datetime.now(timezone.utc),
    )
    assert capture.source_time_raw == "165207"
