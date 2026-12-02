import hashlib
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from ai_kiwoom_gateway.capture.adapter_realtime_raw_builder import AdapterRealtimeRawCaptureBuilder
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import build_realtime_ingress_identity

SEOUL = ZoneInfo("Asia/Seoul")


@pytest.mark.parametrize(("endpoint", "clock_fid", "event_type", "real_type"), [
    ("0B", "20", "STOCK_TRADE_RAW", "주식체결"),
    ("0D", "21", "STOCK_ORDERBOOK_RAW", "주식호가잔량"),
])
def test_builder_uses_frozen_v01_enums_and_preserves_adapter_ingress(endpoint, clock_fid, event_type, real_type):
    now = datetime.now(timezone.utc)
    fields = {clock_fid: now.astimezone(SEOUL).strftime("%H%M%S"), "10": "-100", "15": "+1"}
    event = {
        "SchemaVersion": "0.1", "EventType": event_type,
        "Symbol": "005930", "RealType": real_type, "AdapterSequence": 77,
        "ReceivedAt": now.isoformat(), "Fields": fields, "ExecutionEnabled": False,
    }
    identity = build_realtime_ingress_identity(event)
    capture = AdapterRealtimeRawCaptureBuilder().build_capture(
        event, identity=identity, session_id="test-session",
        collector_id="test-adapter", collector_sequence=1,
    )
    assert capture.source_channel == "KIWOOM_OPENAPI_PLUS"
    assert capture.transport == "OCX_REALTIME"
    assert capture.request_context["ingress"] == "WINDOWS_ADAPTER_LOCAL_HTTP"
    assert capture.request_context["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
    assert capture.request_context["adapter_sequence"] == 77
    assert capture.source_time_raw == fields[clock_fid]
    assert json.loads(capture.payload_raw)["values"] == fields
    assert capture.payload_sha256 == hashlib.sha256(capture.payload_raw).hexdigest()
