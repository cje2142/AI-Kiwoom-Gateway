import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.normalizer.openapi_futures_trade import (
    normalize_openapi_futures_trade,
)


def _record():
    native = {
        "schema_version": "0.1",
        "event_type": "FUTURES_TRADE_RAW",
        "symbol": "A016C000",
        "real_type": "선물시세",
        "adapter_sequence": 7,
        "received_at": "2026-09-24T01:00:01+00:00",
        "fields": {
            "20": "100000",
            "10": "-1128.50",
            "11": "+2.10",
            "12": "+0.19",
            "27": "-1128.55",
            "28": "-1128.50",
            "15": "+3",
            "13": "123456",
            "14": "987654",
            "16": "1126.20",
            "17": "+1130.10",
            "18": "-1124.80",
            "195": "54321",
            "181": "-120",
            "196": "+15",
            "182": "1128.40",
            "183": "-0.10",
            "184": "+0.05",
            "186": "-0.01",
            "197": "1128.60",
            "246": "54000",
            "247": "55000",
            "248": "53000",
        },
        "source_verification": "VERIFIED_DIRECT_FID_REGISTRY",
        "execution_enabled": False,
    }
    return {
        "capture_id": "cap-ft",
        "store_sequence": 21,
        "session_id": "s",
        "collector_id": "openapi",
        "collector_sequence": 7,
        "source_endpoint": "openapi_plus.futures.trades",
        "request_id": None,
        "subscription_id": "front",
        "received_at": "2026-09-24T01:00:01+00:00",
        "payload_raw_utf8": json.dumps(native, ensure_ascii=False),
    }


def test_trade_normalizer_preserves_price_sign_and_maps_trade_side() -> None:
    c = normalize_openapi_futures_trade(
        _record(),
        normalized_at=datetime(2026, 9, 24, 2, tzinfo=timezone.utc),
    )
    assert c["event_type"] == "FUTURES_TRADE_PRINT"
    assert c["source_time"] == "2026-09-24T10:00:00+09:00"
    assert c["payload"]["trade"]["current_price_native_signed"] == "-1128.50"
    assert c["payload"]["trade"]["current_price"] == "1128.50"
    assert c["payload"]["trade"]["best_ask"] == "1128.55"
    assert c["payload"]["trade"]["best_bid"] == "1128.50"
    assert c["payload"]["trade"]["trade_side"] == "BUY"
    assert c["payload"]["trade"]["trade_quantity_contract"] == 3
    assert c["payload"]["position"]["open_interest_contract"] == 54321
    assert c["payload"]["position"]["open_interest_change_contract"] == 15
    assert c["payload"]["basis"]["market_basis_native"] == "-0.10"
    assert c["payload"]["market"]["open"] == "1126.20"
    assert c["payload"]["market"]["high"] == "1130.10"
    assert c["payload"]["market"]["low"] == "1124.80"
    assert c["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"


def test_trade_normalizer_is_semantically_deterministic() -> None:
    a = normalize_openapi_futures_trade(
        _record(),
        normalized_at=datetime(2026, 9, 24, 2, tzinfo=timezone.utc),
    )
    b = normalize_openapi_futures_trade(
        _record(),
        normalized_at=datetime(2026, 9, 24, 3, tzinfo=timezone.utc),
    )
    a.pop("normalized_at")
    b.pop("normalized_at")
    assert a == b
