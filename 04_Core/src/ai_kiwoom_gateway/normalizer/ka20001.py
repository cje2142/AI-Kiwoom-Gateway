"""ka20001 MARKET_INDEX_BREADTH normalizer."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Mapping

from ai_kiwoom_gateway.normalizer.market_rest_common import (
    MarketNormalizationError,
    direction_prefixed_decimal,
    load_json_object,
    parse_decimal,
    parse_int,
)


NORMALIZER_VERSION = "ka20001-0.2.1"
_MARKET = {"0": ("KOSPI", "001"), "1": ("KOSDAQ", "101")}


def normalize_ka20001_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    if record.get("source_endpoint") != "ka20001":
        raise MarketNormalizationError("record source_endpoint must be ka20001")
    context = load_json_object(record, "request_context_json")
    payload = load_json_object(record, "payload_raw")
    if payload.get("return_code") != 0:
        raise MarketNormalizationError("provider return_code must be zero")

    market_info = _MARKET.get(str(context.get("mrkt_tp")))
    if market_info is None:
        raise MarketNormalizationError("unsupported ka20001 market code")
    market, aggregate_code = market_info
    sector_code = str(context.get("inds_cd", "")).strip()
    if len(sector_code) != 3 or not sector_code.isdigit():
        raise MarketNormalizationError("ka20001 inds_cd must be 3 digits")
    is_market = sector_code == aggregate_code
    event_type = "MARKET_INDEX_BREADTH" if is_market else "SECTOR_INDEX"
    asset_class = "KOREAN_MARKET" if is_market else "KOREAN_SECTOR"

    required = (
        "cur_prc","pred_pre","flu_rt","trde_qty","trde_prica",
        "trde_frmatn_stk_num","upl","rising","stdns","fall","lst",
    )
    missing = [x for x in required if x not in payload]
    if missing:
        raise MarketNormalizationError(f"missing ka20001 fields: {missing}")

    current = direction_prefixed_decimal("cur_prc", payload["cur_prc"])
    change = parse_decimal("pred_pre", payload["pred_pre"])
    change_pct = parse_decimal("flu_rt", payload["flu_rt"])
    adv = parse_int("rising", payload["rising"])
    dec = parse_int("fall", payload["fall"])
    unchanged = parse_int("stdns", payload["stdns"])
    upper = parse_int("upl", payload["upl"])
    lower = parse_int("lst", payload["lst"])
    formed = parse_int("trde_frmatn_stk_num", payload["trde_frmatn_stk_num"])
    if min(adv, dec, unchanged, upper, lower, formed) < 0:
        raise MarketNormalizationError("breadth counts must be non-negative")

    capture_id = str(record["capture_id"])
    store_sequence = int(record["store_sequence"])
    material = (
        f"{capture_id}|{store_sequence}|ka20001|{market}|{sector_code}|{NORMALIZER_VERSION}"
    ).encode()
    candidate_id = hashlib.sha256(material).hexdigest()
    clock = normalized_at or datetime.now(timezone.utc)

    return [{
        "candidate_schema_version": "0.1",
        "normalizer_version": NORMALIZER_VERSION,
        "candidate_id": candidate_id,
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "ka20001",
        "transport": "REST",
        "event_type": event_type,
        "asset_class": asset_class,
        "symbol": None if is_market else sector_code,
        "market": market,
        "source_time": None,
        "source_time_quality": "MISSING",
        "received_at": str(record["received_at"]),
        "normalized_at": clock.isoformat(),
        "lineage": {
            "capture_id": capture_id,
            "collector_id": str(record["collector_id"]),
            "collector_sequence": int(record["collector_sequence"]),
            "request_id": record.get("request_id"),
            "subscription_id": None,
            "row_index": None,
            "field_map_version": "0.1",
            "collector_contract_version": "0.1",
            "store_sequence": store_sequence,
        },
        "normalization": {
            "status": "OK",
            "parsed_fields": len(required),
            "missing_fields": [],
            "invalid_fields": [],
            "transformations": [
                "cur_prc:direction_prefix_removed_by_absolute_decimal"
            ],
            "notes": [
                "Production runtime 2026-09-28 directly verified aggregate market index signs as direction prefixes.",
                "Non-aggregate inds_cd is emitted as SECTOR_INDEX; sector DIRECT_RUNTIME remains separately gated.",
                "No response source timestamp exists in the summary; runtime freshness uses received_at.",
                "Volume/turnover remain native as-reported context and are not canonicalized.",
            ],
        },
        "payload": {
            "scope": {
                "sector_code": sector_code,
                "is_market_aggregate": is_market,
            },
            "index": {
                "name": market if is_market else sector_code,
                "value": current,
                "change": format(change, "f"),
                "change_pct": format(change_pct, "f"),
                "volume_native": parse_int("trde_qty", payload["trde_qty"]),
                "turnover_native": parse_int("trde_prica", payload["trde_prica"]),
            },
            "breadth": {
                "advancers": adv,
                "decliners": dec,
                "unchanged": unchanged,
                "upper_limit": upper,
                "lower_limit": lower,
                "formed_stocks": formed,
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
            "native_unit_semantics": {
                "index": "INDEX_POINT",
                "volume": "NATIVE_AS_REPORTED_SCALE_NOT_CANONICALIZED",
                "turnover": "NATIVE_AS_REPORTED_SCALE_NOT_CANONICALIZED",
            },
        },
    }]
