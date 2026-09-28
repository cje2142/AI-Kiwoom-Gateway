"""Deterministic OpenAPI+ KOSPI200 futures trade normalizer."""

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


NORMALIZER_VERSION = "openapi-futures-trade-0.1.1"
ENDPOINT = "openapi_plus.futures.trades"
_EVENT_TYPE = "FUTURES_TRADE_RAW"


def _absolute_decimal(value: str | None) -> str | None:
    if value is None:
        return None
    return value.lstrip("+-")


def normalize_openapi_futures_trade(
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
    required = ("20", "10", "15", "13", "195", "196")
    missing_required = [
        fid for fid in required
        if fid not in fields or fields[fid] in (None, "")
    ]
    if missing_required:
        raise RealtimeNormalizationError(
            f"futures trade missing required FIDs: {missing_required}"
        )

    received = parse_received_at(record)
    source_time = derive_source_time(
        hhmmss=fields["20"],
        received_at=received,
    )
    symbol = str(native["symbol"]).strip()

    current_price = parse_decimal("10", fields["10"])
    signed_trade_quantity = parse_int("15", fields["15"])
    cumulative_volume = parse_int("13", fields["13"])
    open_interest = parse_int("195", fields["195"])
    open_interest_change = parse_int("196", fields["196"])

    if cumulative_volume < 0 or open_interest < 0:
        raise RealtimeNormalizationError(
            "futures cumulative volume/open interest must be non-negative"
        )

    if signed_trade_quantity > 0:
        trade_side = "BUY"
    elif signed_trade_quantity < 0:
        trade_side = "SELL"
    else:
        trade_side = "FLAT"

    optional_decimal_fids = (
        "11", "12", "27", "28", "14", "16", "17", "18",
        "182", "183", "184", "186", "197",
    )
    decimal_values: dict[str, str | None] = {}
    missing_fields: list[str] = []
    for fid in optional_decimal_fids:
        decimal_values[fid] = optional_decimal(fid, fields)
        if decimal_values[fid] is None:
            missing_fields.append(fid)

    optional_int_fids = ("181", "246", "247", "248")
    int_values: dict[str, int | None] = {}
    for fid in optional_int_fids:
        int_values[fid] = optional_int(fid, fields)
        if int_values[fid] is None:
            missing_fields.append(fid)

    payload = {
        "trade": {
            "current_price_native_signed": current_price,
            "current_price": _absolute_decimal(current_price),
            "signed_trade_quantity_contract": signed_trade_quantity,
            "trade_quantity_contract": abs(signed_trade_quantity),
            "trade_side": trade_side,
            "trade_side_semantics": "VERIFIED_FID15_POSITIVE_BUY_NEGATIVE_SELL",
            "previous_difference_native_signed": decimal_values["11"],
            "return_pct": decimal_values["12"],
            "best_ask_native_signed": decimal_values["27"],
            "best_ask": _absolute_decimal(decimal_values["27"]),
            "best_bid_native_signed": decimal_values["28"],
            "best_bid": _absolute_decimal(decimal_values["28"]),
        },
        "market": {
            "cumulative_volume_contract": cumulative_volume,
            "cumulative_turnover_native": decimal_values["14"],
            "open_native_signed": decimal_values["16"],
            "open": _absolute_decimal(decimal_values["16"]),
            "high_native_signed": decimal_values["17"],
            "high": _absolute_decimal(decimal_values["17"]),
            "low_native_signed": decimal_values["18"],
            "low": _absolute_decimal(decimal_values["18"]),
        },
        "position": {
            "open_interest_contract": open_interest,
            "open_interest_change_contract": open_interest_change,
            "open_interest_previous_day_change_contract": int_values["181"],
            "opening_open_interest_contract": int_values["246"],
            "high_open_interest_contract": int_values["247"],
            "low_open_interest_contract": int_values["248"],
        },
        "basis": {
            "theoretical_price_native": decimal_values["182"],
            "market_basis_native": decimal_values["183"],
            "theoretical_basis_native": decimal_values["184"],
            "divergence_native": decimal_values["186"],
            "kospi200_native": decimal_values["197"],
        },
        "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        "native_unit_semantics": {
            "trade_quantity": "CONTRACT",
            "cumulative_volume": "CONTRACT",
            "open_interest": "CONTRACT",
            "price": "VERIFIED_INDEX_POINT_DIRECTION_PREFIX_TO_ABSOLUTE_PRICE",
            "cumulative_turnover": "NATIVE_UNIT_PENDING_DIRECT_RUNTIME",
            "basis": "NATIVE_DECIMAL_PRESERVED",
        },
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
            event_type="FUTURES_TRADE_PRINT",
            normalizer_version=NORMALIZER_VERSION,
        ),
        "source": "KIWOOM",
        "source_channel": "KIWOOM_OPENAPI_PLUS",
        "source_endpoint": ENDPOINT,
        "transport": "OCX_REALTIME",
        "event_type": "FUTURES_TRADE_PRINT",
        "asset_class": "KOSPI200_FUTURES",
        "symbol": symbol,
        "market": "KRX",
        "source_time": source_time.isoformat(),
        "source_time_quality": "DERIVED_DATE",
        "received_at": received.isoformat(),
        "normalized_at": clock.isoformat(),
        "lineage": line,
        "normalization": {
            "status": "OK",
            "parsed_fields": len(required)
                + sum(v is not None for v in decimal_values.values())
                + sum(v is not None for v in int_values.values()),
            "missing_fields": sorted(set(missing_fields)),
            "invalid_fields": [],
            "transformations": [
                "FID15:verified_sign_to_trade_side_and_absolute_contract_quantity",
                "price:production_runtime_20260928_direction_prefix_to_absolute_price",
            ],
            "notes": [
                "Production runtime 2026-09-28 verified futures traded/quoted/OHLC price signs as direction prefixes; canonical prices use absolute values while native signed values remain preserved.",
                "Participant identity remains HOLD and is never inferred from microstructure.",
                "FID20 supplies HHMMSS; date is derived from received_at in Asia/Seoul.",
            ],
        },
        "payload": payload,
    }
