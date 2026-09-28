from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka20001_candidate,
    evaluate_ka10051_market_candidate,
)


def _candidate(endpoint, event_type):
    return {
        "source_endpoint": endpoint,
        "event_type": event_type,
        "source_time": None,
        "source_time_quality": "MISSING",
        "payload": {},
        "normalization": {"status":"OK"},
    }


def test_market_rest_quality_is_degraded_before_direct_runtime() -> None:
    a=evaluate_ka20001_candidate(_candidate("ka20001","MARKET_INDEX_BREADTH"))
    b=evaluate_ka10051_market_candidate(_candidate("ka10051","MARKET_INVESTOR_FLOW"))
    assert a.data_quality == "PARTIAL" and a.quality_report["gate_action"] == "DEGRADED"
    assert b.data_quality == "PARTIAL" and b.quality_report["gate_action"] == "DEGRADED"


def test_market_rest_quality_accepts_explicit_direct_runtime() -> None:
    a = evaluate_ka20001_candidate(
        _candidate("ka20001", "MARKET_INDEX_BREADTH"),
        source_verification="DIRECT_RUNTIME",
    )
    b = evaluate_ka10051_market_candidate(
        _candidate("ka10051", "MARKET_INVESTOR_FLOW"),
        source_verification="DIRECT_RUNTIME",
    )
    assert a.data_quality == "VERIFIED"
    assert a.quality_report["gate_action"] == "ACCEPT"
    assert b.data_quality == "VERIFIED"
    assert b.quality_report["gate_action"] == "ACCEPT"
