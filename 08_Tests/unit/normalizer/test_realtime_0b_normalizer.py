import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record


def _record(*, symbol="005930", trade_qty="+82"):
    entry = {
        "type": "0B",
        "name": "주식체결",
        "item": symbol,
        "values": {
            "20": "165208",
            "10": "-20800",
            "11": "-50",
            "12": "-0.24",
            "27": "-20800",
            "28": "-20700",
            "15": trade_qty,
            "13": "30379732",
            "14": "632640",
            "16": "20850",
            "17": "+21150",
            "18": "-20450",
            "25": "5",
            "290": "2",
            "9081": "1",
        },
    }
    return {
        "capture_id": "cap-0b",
        "store_sequence": 11,
        "session_id": "s",
        "collector_id": "rt",
        "collector_sequence": 1,
        "source_endpoint": "0B",
        "request_id": None,
        "subscription_id": "sub",
        "received_at": "2026-09-24T16:52:09+09:00",
        "payload_raw_utf8": json.dumps(entry),
    }


def test_0b_normalizes_verified_trade_side_units_and_direction_prefix_price() -> None:
    candidate = normalize_0b_record(
        _record(),
        normalized_at=datetime(2026, 9, 24, 8, tzinfo=timezone.utc),
    )
    assert candidate["event_type"] == "TRADE_PRINT"
    assert candidate["source_time"] == "2026-09-24T16:52:08+09:00"
    assert candidate["payload"]["trade"]["trade_side"] == "BUY"
    assert candidate["payload"]["trade"]["trade_quantity_share"] == 82
    assert candidate["normalizer_version"] == "realtime-0B-0.1.1"
    assert candidate["payload"]["trade"]["current_price_native_signed_krw"] == -20800
    assert candidate["payload"]["trade"]["current_price_krw"] == 20800
    assert candidate["payload"]["trade"]["best_ask_krw"] == 20800
    assert candidate["payload"]["trade"]["best_bid_krw"] == 20700
    assert candidate["payload"]["market"]["high_price_native_signed_krw"] == 21150
    assert candidate["payload"]["market"]["high_price_krw"] == 21150
    assert candidate["payload"]["market"]["cumulative_turnover_krw"] == 632_640_000_000
    assert candidate["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"
    assert "price:production_runtime_20260928_direction_prefix_to_absolute_price" in candidate["normalization"]["transformations"]


def test_0b_negative_trade_quantity_is_sell_with_absolute_size() -> None:
    candidate = normalize_0b_record(_record(trade_qty="-17"))
    assert candidate["payload"]["trade"]["trade_side"] == "SELL"
    assert candidate["payload"]["trade"]["signed_trade_quantity_share"] == -17
    assert candidate["payload"]["trade"]["trade_quantity_share"] == 17


def test_0b_verified_nxt_suffix_is_canonicalized() -> None:
    candidate = normalize_0b_record(_record(symbol="005930_NX"))
    assert candidate["symbol"] == "005930"
    assert candidate["market"] == "NXT"
    assert "symbol:verified_NXT_suffix_removed" in candidate["normalization"]["transformations"]
