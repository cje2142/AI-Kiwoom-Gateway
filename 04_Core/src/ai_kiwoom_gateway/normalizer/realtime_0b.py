"""Deterministic Kiwoom 0B TRADE_PRINT normalizer."""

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


NORMALIZER_VERSION = "realtime-0B-0.1.1"
_REQUIRED = ("20", "10", "15", "13")
_OPTIONAL_PRICE = ("11", "27", "28", "16", "17", "18")
_OPTIONAL_FIELDS = (
    "12", "14", "25", "290", "9081", "228", "1030", "1031",
    "1315", "1316", "1314"
)


def normalize_0b_record(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> dict[str, Any]:
    if str(record.get("source_endpoint")) != "0B":
        raise RealtimeNormalizationError("record source_endpoint must be 0B")

    entry = load_native_entry(record, endpoint="0B")
    values = entry["values"]
    missing = [fid for fid in _REQUIRED if fid not in values or values[fid] in (None, "")]
    if missing:
        raise RealtimeNormalizationError(f"0B missing required FIDs: {missing}")

    received = parse_received_at(record)
    source_time = derive_source_time(hhmmss=values["20"], received_at=received)
    raw_symbol = str(entry["item"]).strip()
    symbol, market, symbol_transform = canonical_symbol(raw_symbol)

    current_price = parse_int("10", values["10"])
    signed_trade_quantity = parse_int("15", values["15"])
    cumulative_volume = parse_int("13", values["13"])
    if cumulative_volume < 0:
        raise RealtimeNormalizationError("13 cumulative volume must be non-negative")

    if signed_trade_quantity > 0:
        trade_side = "BUY"
    elif signed_trade_quantity < 0:
        trade_side = "SELL"
    else:
        trade_side = "FLAT"

    optional_missing: list[str] = []
    parsed_optional: dict[str, Any] = {}
    for fid in _OPTIONAL_PRICE:
        parsed_optional[fid] = optional_int(fid, values)
        if parsed_optional[fid] is None:
            optional_missing.append(fid)

    change_pct = optional_decimal("12", values)
    if change_pct is None:
        optional_missing.append("12")

    cumulative_turnover_native = optional_int("14", values)
    if cumulative_turnover_native is None:
        optional_missing.append("14")
    cumulative_turnover_krw = (
        cumulative_turnover_native * 1_000_000
        if cumulative_turnover_native is not None
        else None
    )

    for fid in ("25", "290", "9081"):
        if fid not in values or values[fid] in (None, ""):
            optional_missing.append(fid)

    transformations = [
        "15:verified_sign_to_trade_side_and_absolute_quantity",
        "14:million_KRW_to_KRW_x1000000" if cumulative_turnover_native is not None else "14:missing",
        "price:production_runtime_20260928_direction_prefix_to_absolute_price",
    ]
    if symbol_transform:
        transformations.append(symbol_transform)

    payload = {
        "raw_symbol": raw_symbol,
        "trade": {
            "current_price_native_signed_krw": current_price,
            "current_price_krw": abs(current_price),
            "signed_trade_quantity_share": signed_trade_quantity,
            "trade_quantity_share": abs(signed_trade_quantity),
            "trade_side": trade_side,
            "trade_side_semantics": "VERIFIED_FID15_POSITIVE_BUY_NEGATIVE_SELL",
            "previous_difference_native_signed_krw": parsed_optional["11"],
            "change_pct": change_pct,
            "best_ask_native_signed_krw": parsed_optional["27"],
            "best_ask_krw": (
                abs(parsed_optional["27"]) if parsed_optional["27"] is not None else None
            ),
            "best_bid_native_signed_krw": parsed_optional["28"],
            "best_bid_krw": (
                abs(parsed_optional["28"]) if parsed_optional["28"] is not None else None
            ),
        },
        "market": {
            "cumulative_volume_share": cumulative_volume,
            "cumulative_turnover_krw": cumulative_turnover_krw,
            "open_price_native_signed_krw": parsed_optional["16"],
            "open_price_krw": (
                abs(parsed_optional["16"]) if parsed_optional["16"] is not None else None
            ),
            "high_price_native_signed_krw": parsed_optional["17"],
            "high_price_krw": (
                abs(parsed_optional["17"]) if parsed_optional["17"] is not None else None
            ),
            "low_price_native_signed_krw": parsed_optional["18"],
            "low_price_krw": (
                abs(parsed_optional["18"]) if parsed_optional["18"] is not None else None
            ),
            "previous_sign_code": (
                str(values["25"]).strip()
                if values.get("25") not in (None, "")
                else None
            ),
            "session_code": (
                str(values["290"]).strip()
                if values.get("290") not in (None, "")
                else None
            ),
            "exchange_code": (
                str(values["9081"]).strip()
                if values.get("9081") not in (None, "")
                else None
            ),
        },
        "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        "native_unit_semantics": {
            "price": "VERIFIED_ONE_KRW_DIRECTION_PREFIX_TO_ABSOLUTE_PRICE",
            "trade_quantity": "VERIFIED_ONE_SHARE_TRUE_SIGNED_VALUE",
            "cumulative_volume": "VERIFIED_ONE_SHARE",
            "cumulative_turnover": "VERIFIED_MILLION_KRW_TO_KRW_X1000000",
            "percentage": "PERCENT",
        },
    }

    normalized_clock = normalized_at or datetime.now(timezone.utc)
    line = lineage(record)
    return {
        "candidate_schema_version": "0.1",
        "normalizer_version": NORMALIZER_VERSION,
        "candidate_id": stable_candidate_id(
            capture_id=line["capture_id"],
            store_sequence=line["store_sequence"],
            source_endpoint="0B",
            event_type="TRADE_PRINT",
            normalizer_version=NORMALIZER_VERSION,
        ),
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "0B",
        "transport": "WEBSOCKET",
        "event_type": "TRADE_PRINT",
        "asset_class": "KOREAN_EQUITY",
        "symbol": symbol,
        "market": market,
        "source_time": source_time.isoformat(),
        "source_time_quality": "DERIVED_DATE",
        "received_at": received.isoformat(),
        "normalized_at": normalized_clock.isoformat(),
        "lineage": line,
        "normalization": {
            "status": "OK",
            "parsed_fields": 4 + sum(
                1 for value in parsed_optional.values() if value is not None
            ) + (1 if change_pct is not None else 0) + (1 if cumulative_turnover_native is not None else 0),
            "missing_fields": sorted(set(optional_missing)),
            "invalid_fields": [],
            "transformations": transformations,
            "notes": [
                "0B trade sign FID15 is authoritative for BUY/SELL execution side.",
                "Production runtime 2026-09-28 verified stock price signs as direction prefixes; canonical KRW prices use absolute values while native signed values remain preserved.",
                "Source date is derived from received_at in Asia/Seoul; FID20 supplies HHMMSS.",
            ],
        },
        "payload": payload,
    }
