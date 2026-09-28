"""Deterministic OpenAPI+ KOSPI200 futures orderbook normalizer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from ai_kiwoom_gateway.normalizer.openapi_futures_common import (
    load_openapi_futures_native,
)
from ai_kiwoom_gateway.normalizer.realtime_common import (
    RealtimeNormalizationError,
    derive_source_time,
    lineage,
    optional_decimal,
    optional_int,
    parse_decimal,
    parse_int,
    parse_received_at,
    stable_candidate_id,
)


NORMALIZER_VERSION = "openapi-futures-orderbook-0.1.1"
ENDPOINT = "openapi_plus.futures.orderbook"
_EVENT_TYPE = "FUTURES_ORDERBOOK_RAW"


def _absolute_decimal(value: str | None) -> str | None:
    if value is None:
        return None
    return value.lstrip("+-")


def _level_fids(level: int) -> tuple[str, str, str, str, str, str, str, str]:
    return (
        str(40 + level),
        str(60 + level),
        str(80 + level),
        str(100 + level),
        str(50 + level),
        str(70 + level),
        str(90 + level),
        str(110 + level),
    )


def normalize_openapi_futures_orderbook(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> dict[str, Any]:
    native = load_openapi_futures_native(
        record,
        endpoint=ENDPOINT,
        native_event_type=_EVENT_TYPE,
    )
    fields = native["fields"]
    if "21" not in fields or fields["21"] in (None, ""):
        raise RealtimeNormalizationError("futures orderbook missing FID21")

    received = parse_received_at(record)
    source_time = derive_source_time(
        hhmmss=fields["21"],
        received_at=received,
    )
    symbol = str(native["symbol"]).strip()

    levels: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    parsed_fields = 1

    for level in range(1, 6):
        ask_p, ask_q, ask_d, ask_c, bid_p, bid_q, bid_d, bid_c = _level_fids(level)
        ask_price_raw = fields.get(ask_p)
        ask_qty_raw = fields.get(ask_q)
        bid_price_raw = fields.get(bid_p)
        bid_qty_raw = fields.get(bid_q)

        ask_missing = ask_price_raw in (None, "") and ask_qty_raw in (None, "")
        bid_missing = bid_price_raw in (None, "") and bid_qty_raw in (None, "")

        if ask_missing and bid_missing:
            missing_fields.extend([ask_p, ask_q, bid_p, bid_q])
            continue
        if (ask_price_raw in (None, "")) != (ask_qty_raw in (None, "")):
            raise RealtimeNormalizationError(
                f"futures orderbook level {level} ask pair incomplete"
            )
        if (bid_price_raw in (None, "")) != (bid_qty_raw in (None, "")):
            raise RealtimeNormalizationError(
                f"futures orderbook level {level} bid pair incomplete"
            )

        ask = None
        bid = None

        if not ask_missing:
            ask_qty = parse_int(ask_q, ask_qty_raw)
            ask_count = optional_int(ask_c, fields)
            if ask_qty < 0 or (ask_count is not None and ask_count < 0):
                raise RealtimeNormalizationError(
                    f"futures orderbook level {level} ask quantity/count negative"
                )
            ask = {
                "price_native_signed": parse_decimal(ask_p, ask_price_raw),
                "price": _absolute_decimal(parse_decimal(ask_p, ask_price_raw)),
                "quantity_contract": ask_qty,
                "quantity_change_contract": optional_int(ask_d, fields),
                "order_count": ask_count,
            }
            parsed_fields += 2
            parsed_fields += int(ask["quantity_change_contract"] is not None)
            parsed_fields += int(ask_count is not None)
            if ask["quantity_change_contract"] is None:
                missing_fields.append(ask_d)
            if ask_count is None:
                missing_fields.append(ask_c)

        if not bid_missing:
            bid_qty = parse_int(bid_q, bid_qty_raw)
            bid_count = optional_int(bid_c, fields)
            if bid_qty < 0 or (bid_count is not None and bid_count < 0):
                raise RealtimeNormalizationError(
                    f"futures orderbook level {level} bid quantity/count negative"
                )
            bid = {
                "price_native_signed": parse_decimal(bid_p, bid_price_raw),
                "price": _absolute_decimal(parse_decimal(bid_p, bid_price_raw)),
                "quantity_contract": bid_qty,
                "quantity_change_contract": optional_int(bid_d, fields),
                "order_count": bid_count,
            }
            parsed_fields += 2
            parsed_fields += int(bid["quantity_change_contract"] is not None)
            parsed_fields += int(bid_count is not None)
            if bid["quantity_change_contract"] is None:
                missing_fields.append(bid_d)
            if bid_count is None:
                missing_fields.append(bid_c)

        levels.append({"level": level, "ask": ask, "bid": bid})

    if not levels:
        raise RealtimeNormalizationError("futures orderbook has no usable levels")
    level1 = next((x for x in levels if x["level"] == 1), None)
    if level1 is None or level1["ask"] is None or level1["bid"] is None:
        raise RealtimeNormalizationError("futures orderbook level1 ask/bid required")

    summary_int_fids = {
        "121": "total_ask_quantity_contract",
        "122": "total_ask_quantity_change_contract",
        "125": "total_bid_quantity_contract",
        "126": "total_bid_quantity_change_contract",
        "128": "net_buy_quantity_contract",
        "137": "quote_net_quantity_contract",
        "13": "cumulative_volume_contract",
        "292": "expected_execution_volume_contract",
    }
    summary: dict[str, Any] = {}
    for fid, name in summary_int_fids.items():
        value = optional_int(fid, fields)
        summary[name] = value
        if value is None:
            missing_fields.append(fid)
        else:
            parsed_fields += 1

    for name in (
        "total_ask_quantity_contract",
        "total_bid_quantity_contract",
        "cumulative_volume_contract",
        "expected_execution_volume_contract",
    ):
        if summary[name] is not None and summary[name] < 0:
            raise RealtimeNormalizationError(
                f"futures orderbook {name} must be non-negative"
            )

    summary["best_ask_native_signed"] = optional_decimal("27", fields)
    summary["best_ask"] = _absolute_decimal(summary["best_ask_native_signed"])
    summary["best_bid_native_signed"] = optional_decimal("28", fields)
    summary["best_bid"] = _absolute_decimal(summary["best_bid_native_signed"])
    summary["expected_execution_price_native_signed"] = optional_decimal("23", fields)
    for fid, name in (
        ("27", "best_ask_native_signed"),
        ("28", "best_bid_native_signed"),
        ("23", "expected_execution_price_native_signed"),
    ):
        if summary[name] is None:
            missing_fields.append(fid)
        else:
            parsed_fields += 1

    full_depth = all(
        any(item["level"] == level for item in levels)
        for level in range(1, 6)
    )

    payload = {
        "levels": levels,
        "summary": summary,
        "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        "native_unit_semantics": {
            "price": "VERIFIED_INDEX_POINT_DIRECTION_PREFIX_TO_ABSOLUTE_PRICE",
            "quantity": "CONTRACT",
            "quantity_delta": "SIGNED_CONTRACT_AS_REPORTED",
            "order_count": "COUNT",
        },
        "level_order_policy": "NATIVE_FID_ORDER_NO_RESORT",
        "participant_identity": {
            "verification_status": "HOLD",
            "foreign_net_buy": None,
            "institution_net_buy": None,
        },
    }

    clock = normalized_at or datetime.now(timezone.utc)
    line = lineage(record)
    return {
        "candidate_schema_version": "0.1",
        "normalizer_version": NORMALIZER_VERSION,
        "candidate_id": stable_candidate_id(
            capture_id=line["capture_id"],
            store_sequence=line["store_sequence"],
            source_endpoint=ENDPOINT,
            event_type="FUTURES_ORDERBOOK_SNAPSHOT",
            normalizer_version=NORMALIZER_VERSION,
        ),
        "source": "KIWOOM",
        "source_channel": "KIWOOM_OPENAPI_PLUS",
        "source_endpoint": ENDPOINT,
        "transport": "OCX_REALTIME",
        "event_type": "FUTURES_ORDERBOOK_SNAPSHOT",
        "asset_class": "KOSPI200_FUTURES",
        "symbol": symbol,
        "market": "KRX",
        "source_time": source_time.isoformat(),
        "source_time_quality": "DERIVED_DATE",
        "received_at": received.isoformat(),
        "normalized_at": clock.isoformat(),
        "lineage": line,
        "normalization": {
            "status": "OK" if full_depth else "PARTIAL",
            "parsed_fields": parsed_fields,
            "missing_fields": sorted(set(missing_fields)),
            "invalid_fields": [],
            "transformations": [
                "price:production_runtime_20260928_direction_prefix_to_absolute_price"
            ],
            "notes": [
                "Five-level depth preserves native FID order and is never resorted.",
                "Production runtime 2026-09-28 verified five-level futures quote price signs as direction prefixes; canonical prices use absolute values while native signed values remain preserved.",
                "Participant identity remains HOLD and is never inferred from orderbook pressure.",
                "FID21 supplies HHMMSS; date is derived from received_at in Asia/Seoul.",
            ],
        },
        "payload": payload,
    }
