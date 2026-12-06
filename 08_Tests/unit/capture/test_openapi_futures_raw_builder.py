from ai_kiwoom_gateway.capture.openapi_futures_raw_builder import (
    OpenApiFuturesRawBuilder,
)


def test_openapi_trade_event_builds_raw_capture_without_normalization() -> None:
    event = {
        "SchemaVersion": "0.1",
        "SourceIdentity": "install-a/epoch-a",
        "EventType": "FUTURES_TRADE_RAW",
        "Symbol": "A016C000",
        "RealType": "선물시세",
        "AdapterSequence": 7,
        "ReceivedAt": "2026-09-24T10:00:00+00:00",
        "Fields": {"20": "190000", "15": "+3", "195": "12345"},
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }
    capture = OpenApiFuturesRawBuilder().build(
        event,
        session_id="s",
        collector_id="c",
    )
    assert capture.source_channel == "KIWOOM_OPENAPI_PLUS"
    assert capture.source_endpoint == "openapi_plus.futures.trades"
    assert capture.transport == "OCX_REALTIME"
    assert capture.collector_sequence == 7
    assert capture.source_time_raw == "190000"
    assert b'"source_identity":"install-a/epoch-a"' in capture.payload_raw
    assert capture.source_time is None
    assert capture.execution_enabled if hasattr(capture, "execution_enabled") else True
    assert b'"15":"+3"' in capture.payload_raw

    missing_identity = dict(event)
    missing_identity.pop("SourceIdentity")
    import pytest
    with pytest.raises(ValueError, match="source identity"):
        OpenApiFuturesRawBuilder().build(
            missing_identity,
            session_id="s",
            collector_id="c",
        )
