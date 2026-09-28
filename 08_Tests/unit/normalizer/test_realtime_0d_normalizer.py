import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record


def _record():
    values = {"21": "165207"}
    for level in range(1, 11):
        values[str(40 + level)] = f"+{20800 + level * 100}"
        values[str(60 + level)] = str(level * 100)
        values[str(80 + level)] = str(level)
        values[str(50 + level)] = f"-{20750 - level * 50}"
        values[str(70 + level)] = str(level * 200)
        values[str(90 + level)] = str(-level)
    values.update({
        "121": "12622527",
        "122": "-1036021",
        "125": "14453430",
        "126": "+1062126",
        "23": "20850",
        "24": "332941",
        "128": "+1830903",
        "129": "114.51",
        "138": "-1830903",
        "139": "87.33",
        "13": "30379650",
    })
    entry = {
        "type": "0D",
        "name": "주식호가잔량",
        "item": "005930",
        "values": values,
    }
    return {
        "capture_id": "cap-0d",
        "store_sequence": 12,
        "session_id": "s",
        "collector_id": "rt",
        "collector_sequence": 2,
        "source_endpoint": "0D",
        "request_id": None,
        "subscription_id": "sub",
        "received_at": "2026-09-24T16:52:08+09:00",
        "payload_raw_utf8": json.dumps(entry),
    }


def test_0d_normalizes_ten_levels_in_native_order_without_resorting() -> None:
    candidate = normalize_0d_record(
        _record(),
        normalized_at=datetime(2026, 9, 24, 8, tzinfo=timezone.utc),
    )
    assert candidate["event_type"] == "ORDERBOOK_SNAPSHOT"
    assert candidate["source_time"] == "2026-09-24T16:52:07+09:00"
    levels = candidate["payload"]["levels"]
    assert [x["level"] for x in levels] == list(range(1, 11))
    assert candidate["normalizer_version"] == "realtime-0D-0.1.1"
    assert levels[0]["ask"]["price_native_signed_krw"] == 20900
    assert levels[0]["ask"]["price_krw"] == 20900
    assert levels[0]["bid"]["price_native_signed_krw"] == -20700
    assert levels[0]["bid"]["price_krw"] == 20700
    assert levels[0]["ask"]["quantity_share"] == 100
    assert levels[0]["bid"]["quantity_change_share"] == -1
    assert candidate["normalization"]["status"] == "OK"
    assert candidate["payload"]["level_order_policy"] == "NATIVE_FID_ORDER_NO_RESORT"


def test_0d_preserves_verified_share_units_and_signed_totals() -> None:
    candidate = normalize_0d_record(_record())
    summary = candidate["payload"]["summary"]
    assert summary["total_ask_quantity_share"] == 12_622_527
    assert summary["total_ask_quantity_change_share"] == -1_036_021
    assert summary["total_bid_quantity_share"] == 14_453_430
    assert summary["net_buy_balance_share"] == 1_830_903
    assert summary["expected_execution_price_krw"] == 20_850
    assert candidate["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"
    assert "price:production_runtime_20260928_direction_prefix_to_absolute_price" in candidate["normalization"]["transformations"]
