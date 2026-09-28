from ai_kiwoom_gateway.quality.openapi_futures_orderbook import (
    evaluate_openapi_futures_orderbook,
)
from ai_kiwoom_gateway.quality.openapi_futures_trade import (
    evaluate_openapi_futures_trade,
)


def _candidate(endpoint, event_type, source_time, received_at):
    return {
        "candidate_id": "c",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_OPENAPI_PLUS",
        "source_endpoint": endpoint,
        "transport": "OCX_REALTIME",
        "event_type": event_type,
        "asset_class": "KOSPI200_FUTURES",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": source_time,
        "source_time_quality": "DERIVED_DATE",
        "received_at": received_at,
        "lineage": {"capture_id": "cap"},
        "normalization": {"status": "OK"},
        "payload": {"price_sign_semantics": "PENDING_DIRECT_RUNTIME"},
    }


def test_trade_pending_runtime_is_partial_degraded() -> None:
    c = _candidate(
        "openapi_plus.futures.trades",
        "FUTURES_TRADE_PRINT",
        "2026-09-24T10:00:00+09:00",
        "2026-09-24T10:00:01+09:00",
    )
    r = evaluate_openapi_futures_trade(c, continuity_status="CONTIGUOUS")
    assert r.data_quality == "PARTIAL"
    assert r.quality_report["gate_action"] == "DEGRADED"


def test_trade_can_verify_only_after_direct_runtime_and_price_semantics() -> None:
    c = _candidate(
        "openapi_plus.futures.trades",
        "FUTURES_TRADE_PRINT",
        "2026-09-24T10:00:00+09:00",
        "2026-09-24T10:00:01+09:00",
    )
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    r = evaluate_openapi_futures_trade(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )
    assert r.data_quality == "VERIFIED"
    assert r.quality_report["gate_action"] == "ACCEPT"


def test_orderbook_stale_and_reset_rules() -> None:
    c = _candidate(
        "openapi_plus.futures.orderbook",
        "FUTURES_ORDERBOOK_SNAPSHOT",
        "2026-09-24T10:00:00+09:00",
        "2026-09-24T10:00:05+09:00",
    )
    r = evaluate_openapi_futures_orderbook(c, continuity_status="CONTIGUOUS")
    assert r.data_quality == "STALE"
    assert r.quality_report["gate_action"] == "DEGRADED"

    c["received_at"] = "2026-09-24T10:00:01+09:00"
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    r2 = evaluate_openapi_futures_orderbook(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="RESET_REQUIRED",
    )
    assert r2.data_quality == "PARTIAL"
    assert r2.quality_report["gate_action"] == "DEGRADED"

    r3 = evaluate_openapi_futures_orderbook(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )
    assert r3.data_quality == "VERIFIED"
    assert r3.quality_report["gate_action"] == "ACCEPT"
