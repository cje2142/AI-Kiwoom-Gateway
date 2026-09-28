"""Deterministic Kiwoom 0D ORDERBOOK_SNAPSHOT normalizer."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from ai_kiwoom_gateway.normalizer.realtime_common import (
    RealtimeNormalizationError,
    canonical_symbol,
    derive_source_time,
    lineage,
    load_native_entry,
    optional_decimal,
    optional_int,
    parse_int,
    parse_received_at,
    stable_candidate_id,
)


NORMALIZER_VERSION = "realtime-0D-0.1.1"


def _level_fids(level: int) -> tuple[str, str, str, str, str, str]:
    return (
        str(40 + level),
        str(60 + level),
        str(80 + level),
        str(50 + level),
        str(70 + level),
        str(90 + level),
    )


def normalize_0d_record(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> dict[str, Any]:
    if str(record.get("source_endpoint")) != "0D":
        raise RealtimeNormalizationError("record source_endpoint must be 0D")

    entry = load_native_entry(record, endpoint="0D")
    values = entry["values"]
    if "21" not in values or values["21"] in (None, ""):
        raise RealtimeNormalizationError("0D missing required FID 21")

    received = parse_received_at(record)
    source_time = derive_source_time(hhmmss=values["21"], received_at=received)
    raw_symbol = str(entry["item"]).strip()
    symbol, market, symbol_transform = canonical_symbol(raw_symbol)

    levels: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    parsed_fields = 1

    for level in range(1, 11):
        ask_p, ask_q, ask_d, bid_p, bid_q, bid_d = _level_fids(level)
        ask_price_raw = values.get(ask_p)
        ask_qty_raw = values.get(ask_q)
        bid_price_raw = values.get(bid_p)
        bid_qty_raw = values.get(bid_q)

        ask_missing = ask_price_raw in (None, "") and ask_qty_raw in (None, "")
        bid_missing = bid_price_raw in (None, "") and bid_qty_raw in (None, "")

        if ask_missing and bid_missing:
            missing_fields.extend([ask_p, ask_q, bid_p, bid_q])
            continue
        if (ask_price_raw in (None, "")) != (ask_qty_raw in (None, "")):
            raise RealtimeNormalizationError(
                f"0D level {level} ask price/quantity pair is incomplete"
            )
        if (bid_price_raw in (None, "")) != (bid_qty_raw in (None, "")):
            raise RealtimeNormalizationError(
                f"0D level {level} bid price/quantity pair is incomplete"
            )

        ask = None
        bid = None
        if not ask_missing:
            ask_qty = parse_int(ask_q, ask_qty_raw)
            if ask_qty < 0:
                raise RealtimeNormalizationError(
                    f"0D level {level} ask quantity must be non-negative"
                )
            ask_price = parse_int(ask_p, ask_price_raw)
            ask = {
                "price_native_signed_krw": ask_price,
                "price_krw": abs(ask_price),
                "quantity_share": ask_qty,
                "quantity_change_share": optional_int(ask_d, values),
            }
            parsed_fields += 2 + (1 if ask["quantity_change_share"] is not None else 0)
            if ask["quantity_change_share"] is None:
                missing_fields.append(ask_d)

        if not bid_missing:
            bid_qty = parse_int(bid_q, bid_qty_raw)
            if bid_qty < 0:
                raise RealtimeNormalizationError(
                    f"0D level {level} bid quantity must be non-negative"
                )
            bid_price = parse_int(bid_p, bid_price_raw)
            bid = {
                "price_native_signed_krw": bid_price,
                "price_krw": abs(bid_price),
                "quantity_share": bid_qty,
                "quantity_change_share": optional_int(bid_d, values),
            }
            parsed_fields += 2 + (1 if bid["quantity_change_share"] is not None else 0)
            if bid["quantity_change_share"] is None:
                missing_fields.append(bid_d)

        levels.append({"level": level, "ask": ask, "bid": bid})

    if not levels:
        raise RealtimeNormalizationError("0D contains no usable orderbook levels")
    level1 = next((item for item in levels if item["level"] == 1), None)
    if level1 is None or level1["ask"] is None or level1["bid"] is None:
        raise RealtimeNormalizationError("0D level 1 ask/bid is required")

    optional_names = {
        "121": "total_ask_quantity_share",
        "122": "total_ask_quantity_change_share",
        "125": "total_bid_quantity_share",
        "126": "total_bid_quantity_change_share",
        "23": "expected_execution_price_native_signed_krw",
        "24": "expected_execution_quantity_share",
        "13": "cumulative_volume_share",
        "128": "net_buy_balance_share",
        "138": "net_sell_balance_share",
    }
    summary: dict[str, Any] = {}
    for fid, name in optional_names.items():
        value = optional_int(fid, values)
        summary[name] = value
        if value is None:
            missing_fields.append(fid)
        else:
            parsed_fields += 1

    for name in (
        "total_ask_quantity_share",
        "total_bid_quantity_share",
        "expected_execution_quantity_share",
        "cumulative_volume_share",
    ):
        if summary[name] is not None and summary[name] < 0:
            raise RealtimeNormalizationError(f"0D {name} must be non-negative")

    if summary["expected_execution_price_native_signed_krw"] is not None:
        summary["expected_execution_price_krw"] = abs(
            summary["expected_execution_price_native_signed_krw"]
        )
    else:
        summary["expected_execution_price_krw"] = None

    summary["buy_ratio_pct"] = optional_decimal("129", values)
    summary["sell_ratio_pct"] = optional_decimal("139", values)
    if summary["buy_ratio_pct"] is None:
        missing_fields.append("129")
    else:
        parsed_fields += 1
    if summary["sell_ratio_pct"] is None:
        missing_fields.append("139")
    else:
        parsed_fields += 1

    transformations = [
        "price:production_runtime_20260928_direction_prefix_to_absolute_price"
    ]
    if symbol_transform:
        transformations.append(symbol_transform)

    full_depth = all(
        any(item["level"] == level for item in levels)
        for level in range(1, 11)
    )
    normalization_status = "OK" if full_depth else "PARTIAL"

    payload = {
        "raw_symbol": raw_symbol,
        "levels": levels,
        "summary": summary,
        "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        "native_unit_semantics": {
            "price": "VERIFIED_ONE_KRW_DIRECTION_PREFIX_TO_ABSOLUTE_PRICE",
            "quantity": "VERIFIED_ONE_SHARE",
            "quantity_delta": "SIGNED_SHARE_AS_REPORTED",
            "percentage": "PERCENT",
        },
        "level_order_policy": "NATIVE_FID_ORDER_NO_RESORT",
    }

    normalized_clock = normalized_at or datetime.now(timezone.utc)
    line = lineage(record)
    return {
        "candidate_schema_version": "0.1",
        "normalizer_version": NORMALIZER_VERSION,
        "candidate_id": stable_candidate_id(
            capture_id=line["capture_id"],
            store_sequence=line["store_sequence"],
            source_endpoint="0D",
            event_type="ORDERBOOK_SNAPSHOT",
            normalizer_version=NORMALIZER_VERSION,
        ),
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "0D",
        "transport": "WEBSOCKET",
        "event_type": "ORDERBOOK_SNAPSHOT",
        "asset_class": "KOREAN_EQUITY",
        "symbol": symbol,
        "market": market,
        "source_time": source_time.isoformat(),
        "source_time_quality": "DERIVED_DATE",
        "received_at": received.isoformat(),
        "normalized_at": normalized_clock.isoformat(),
        "lineage": line,
        "normalization": {
            "status": normalization_status,
            "parsed_fields": parsed_fields,
            "missing_fields": sorted(set(missing_fields)),
            "invalid_fields": [],
            "transformations": transformations,
            "notes": [
                "0D levels preserve native FID ordering and are never resorted.",
                "Production runtime 2026-09-28 verified orderbook price signs as direction prefixes; canonical KRW prices use absolute values while native signed values remain preserved.",
                "Source date is derived from received_at in Asia/Seoul; FID21 supplies HHMMSS.",
                "Missing deep levels lower normalization status to PARTIAL but do not synthesize zeros.",
            ],
        },
        "payload": payload,
    }
