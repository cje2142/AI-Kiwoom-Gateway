"""ka10051 market/sector investor-flow normalizer."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Mapping

from ai_kiwoom_gateway.normalizer.market_rest_common import (
    MarketNormalizationError,
    load_json_object,
    parse_int,
)


NORMALIZER_VERSION = "ka10051-0.1.0"
_MARKET = {"0": ("KOSPI", "001"), "1": ("KOSDAQ", "101")}
_AMOUNT_TO_KRW = 100_000_000
_QUANTITY_TO_SHARE = 1_000
_FLOW_FIELDS = {
    "foreign": "frgnr_netprps",
    "institution": "orgn_netprps",
    "individual": "ind_netprps",
    "securities": "sc_netprps",
    "insurance": "insrnc_netprps",
    "investment_trust": "invtrt_netprps",
    "bank": "bank_netprps",
    "fund": "endw_netprps",
    "private_fund": "samo_fund_netprps",
    "other_corporation": "etc_corp_netprps",
    "state": "natn_netprps",
}


def normalize_ka10051_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    if record.get("source_endpoint") != "ka10051":
        raise MarketNormalizationError("record source_endpoint must be ka10051")
    context = load_json_object(record, "request_context_json")
    payload = load_json_object(record, "payload_raw")
    if payload.get("return_code") != 0:
        raise MarketNormalizationError("provider return_code must be zero")
    rows = payload.get("inds_netprps")
    if not isinstance(rows, list):
        raise MarketNormalizationError("inds_netprps must be a list")

    market_info = _MARKET.get(str(context.get("mrkt_tp")))
    if market_info is None:
        raise MarketNormalizationError("unsupported ka10051 market")
    market, aggregate_code = market_info
    mode = str(context.get("amt_qty_tp"))
    if mode not in {"0", "1"}:
        raise MarketNormalizationError("unsupported ka10051 amount/quantity mode")
    scale = _AMOUNT_TO_KRW if mode == "0" else _QUANTITY_TO_SHARE
    unit = "KRW" if mode == "0" else "SHARE"
    scale_status = (
        "VERIFIED_CLI_SPEC_100M_KRW_X100000000"
        if mode == "0"
        else "VERIFIED_CLI_SPEC_1000_SHARE_X1000"
    )

    clock = normalized_at or datetime.now(timezone.utc)
    capture_id = str(record["capture_id"])
    store_sequence = int(record["store_sequence"])
    out: list[dict[str, Any]] = []

    for row_index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise MarketNormalizationError("ka10051 row must be object")
        code = str(row.get("inds_cd", "")).strip()
        name = str(row.get("inds_nm", "")).strip()
        if not code or not name:
            raise MarketNormalizationError("ka10051 sector code/name required")
        values = {}
        for canonical, native in _FLOW_FIELDS.items():
            if native not in row:
                raise MarketNormalizationError(f"ka10051 missing {native}")
            values[canonical] = parse_int(native, row[native]) * scale

        is_market = code == aggregate_code
        event_type = "MARKET_INVESTOR_FLOW" if is_market else "SECTOR_INVESTOR_FLOW"
        material = (
            f"{capture_id}|{store_sequence}|{row_index}|ka10051|"
            f"{event_type}|{mode}|{NORMALIZER_VERSION}"
        ).encode()
        out.append({
            "candidate_schema_version": "0.1",
            "normalizer_version": NORMALIZER_VERSION,
            "candidate_id": hashlib.sha256(material).hexdigest(),
            "source": "KIWOOM",
            "source_channel": "KIWOOM_REST",
            "source_endpoint": "ka10051",
            "transport": "REST",
            "event_type": event_type,
            "asset_class": "KOREAN_MARKET" if is_market else "KOREAN_SECTOR",
            "symbol": None if is_market else code,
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
                "row_index": row_index,
                "field_map_version": "0.1",
                "collector_contract_version": "0.1",
                "store_sequence": store_sequence,
            },
            "normalization": {
                "status": "OK",
                "parsed_fields": len(_FLOW_FIELDS),
                "missing_fields": [],
                "invalid_fields": [],
                "transformations": [f"all_flow_fields:native_x_{scale}"],
                "notes": [
                    "Market aggregate row is selected only by official aggregate sector code 001/101.",
                    "No sector rows are summed to reconstruct market totals.",
                    "No response source timestamp exists; freshness uses received_at.",
                ],
            },
            "payload": {
                "scope": {
                    "sector_code": code,
                    "sector_name": name,
                    "is_market_aggregate": is_market,
                },
                "flow": values,
                "unit": unit,
                "native_unit_semantics": {
                    "request_amt_qty_tp": mode,
                    "scale": scale_status,
                    "canonical_unit": unit,
                },
            },
        })
    return out
