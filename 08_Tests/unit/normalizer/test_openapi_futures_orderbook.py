import json

from ai_kiwoom_gateway.normalizer.openapi_futures_orderbook import (
    normalize_openapi_futures_orderbook,
)


def _record():
    fields = {"21": "100000", "27": "-1128.55", "28": "-1128.50"}
    for level in range(1, 6):
        fields[str(40 + level)] = f"+{1128.50 + level * 0.05:.2f}"
        fields[str(60 + level)] = str(level * 10)
        fields[str(80 + level)] = str(level)
        fields[str(100 + level)] = str(level + 1)
        fields[str(50 + level)] = f"-{1128.50 - level * 0.05:.2f}"
        fields[str(70 + level)] = str(level * 20)
        fields[str(90 + level)] = str(-level)
        fields[str(110 + level)] = str(level + 2)
    fields.update({
        "121": "150",
        "122": "+10",
        "125": "300",
        "126": "-20",
        "128": "+150",
        "137": "-25",
        "13": "123456",
        "23": "-1128.50",
        "292": "12",
    })
    native = {
        "schema_version": "0.1",
        "event_type": "FUTURES_ORDERBOOK_RAW",
        "symbol": "A016C000",
        "real_type": "선물호가잔량",
        "adapter_sequence": 8,
        "received_at": "2026-09-24T01:00:01+00:00",
        "fields": fields,
        "source_verification": "VERIFIED_DIRECT_FID_REGISTRY",
        "execution_enabled": False,
    }
    return {
        "capture_id": "cap-fb",
        "store_sequence": 22,
        "session_id": "s",
        "collector_id": "openapi",
        "collector_sequence": 8,
        "source_endpoint": "openapi_plus.futures.orderbook",
        "request_id": None,
        "subscription_id": "front",
        "received_at": "2026-09-24T01:00:01+00:00",
        "payload_raw_utf8": json.dumps(native, ensure_ascii=False),
    }


def test_orderbook_normalizes_five_levels_without_resorting() -> None:
    c = normalize_openapi_futures_orderbook(_record())
    assert c["event_type"] == "FUTURES_ORDERBOOK_SNAPSHOT"
    assert c["source_time"] == "2026-09-24T10:00:00+09:00"
    levels = c["payload"]["levels"]
    assert [x["level"] for x in levels] == [1, 2, 3, 4, 5]
    assert levels[0]["ask"]["price_native_signed"] == "1128.55"
    assert levels[0]["ask"]["price"] == "1128.55"
    assert levels[0]["bid"]["price_native_signed"] == "-1128.45"
    assert levels[0]["bid"]["price"] == "1128.45"
    assert levels[0]["ask"]["quantity_contract"] == 10
    assert levels[0]["bid"]["quantity_change_contract"] == -1
    assert levels[0]["ask"]["order_count"] == 2
    assert c["normalization"]["status"] == "OK"
    assert c["payload"]["level_order_policy"] == "NATIVE_FID_ORDER_NO_RESORT"
    assert c["payload"]["price_sign_semantics"] == "VERIFIED_DIRECTION_PREFIX"


def test_orderbook_preserves_aggregate_contract_quantities() -> None:
    c = normalize_openapi_futures_orderbook(_record())
    s = c["payload"]["summary"]
    assert s["total_ask_quantity_contract"] == 150
    assert s["total_bid_quantity_contract"] == 300
    assert s["net_buy_quantity_contract"] == 150
    assert s["quote_net_quantity_contract"] == -25
    assert s["expected_execution_volume_contract"] == 12
