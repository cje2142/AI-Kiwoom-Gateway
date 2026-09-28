"""Deterministic ka90005 PROGRAM_FLOW normalizer.

Raw bytes remain immutable Source Truth. This module performs only validated,
field-specific parsing and canonical naming. It never repairs or recomputes
provider aggregates.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping
from zoneinfo import ZoneInfo


NORMALIZER_VERSION = "ka90005-0.2.2"
FIELD_MAP_VERSION = "0.1"
COLLECTOR_CONTRACT_VERSION = "0.1"

_AMOUNT_NATIVE_TO_KRW = 1_000_000
_QUANTITY_NATIVE_TO_SHARE = 1_000

_DOUBLE_SIGN_FIELDS = {
    "dfrt_trde_netprps",
    "dfrt_trde_netprps_qty",
    "ndiffpro_trde_netprps",
    "ndiffpro_trde_netprps_qty",
    "all_netprps",
}

_INTEGER_FIELDS = {
    "dfrt_trde_sel",
    "dfrt_trde_buy",
    "dfrt_trde_netprps",
    "ndiffpro_trde_sel",
    "ndiffpro_trde_buy",
    "ndiffpro_trde_netprps",
    "dfrt_trde_sell_qty",
    "dfrt_trde_buy_qty",
    "dfrt_trde_netprps_qty",
    "ndiffpro_trde_sell_qty",
    "ndiffpro_trde_buy_qty",
    "ndiffpro_trde_netprps_qty",
    "all_sel",
    "all_buy",
    "all_netprps",
    "kospi200",
}

_REQUIRED_FIELDS = {
    "cntr_tm",
    *_INTEGER_FIELDS,
    "basis",
}

_MARKET_FROM_REQUEST = {
    "P00101": "KOSPI",
    "P10102": "KOSDAQ",
    "P001_NX01": "KOSPI",
    "P101_NX02": "KOSDAQ",
    "P001_AL01": "KOSPI",
    "P101_AL02": "KOSDAQ",
}


class NormalizationError(ValueError):
    pass


def _stable_candidate_id(
    *,
    capture_id: str,
    store_sequence: int,
    row_index: int,
) -> str:
    material = (
        f"{capture_id}|{store_sequence}|{row_index}|"
        f"ka90005|PROGRAM_FLOW|{NORMALIZER_VERSION}"
    ).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def _parse_integer(field: str, value: Any) -> tuple[int, str | None]:
    text = str(value).strip().replace(",", "")
    if not text:
        raise NormalizationError(f"{field}: empty numeric string")

    transformation: str | None = None
    if text.startswith("--"):
        if field not in _DOUBLE_SIGN_FIELDS:
            raise NormalizationError(
                f"{field}: unvalidated double-sign numeric form {text!r}"
            )
        digits = text[2:]
        if not digits.isdigit():
            raise NormalizationError(f"{field}: invalid double-sign numeric form")
        transformation = f"{field}:validated_double_minus_to_negative"
        return -int(digits), transformation

    if text[0] in "+-":
        digits = text[1:]
        if not digits.isdigit():
            raise NormalizationError(f"{field}: invalid signed integer")
        return int(text), transformation

    if not text.isdigit():
        raise NormalizationError(f"{field}: invalid integer")
    return int(text), transformation


def _parse_decimal(field: str, value: Any) -> str:
    text = str(value).strip().replace(",", "")
    if not text:
        raise NormalizationError(f"{field}: empty decimal string")
    try:
        decimal_value = Decimal(text)
    except InvalidOperation as exc:
        raise NormalizationError(f"{field}: invalid decimal") from exc
    if not decimal_value.is_finite():
        raise NormalizationError(f"{field}: non-finite decimal")
    return format(decimal_value, "f")


def _parse_optional_decimal(field: str, value: Any) -> str | None:
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    return _parse_decimal(field, text)


def _derive_source_time(
    *,
    request_date: str,
    raw_time: Any,
) -> str:
    date_text = str(request_date)
    time_text = str(raw_time).strip()
    if len(date_text) != 8 or not date_text.isdigit():
        raise NormalizationError("request date must be YYYYMMDD")
    if len(time_text) != 6 or not time_text.isdigit():
        raise NormalizationError("cntr_tm must be HHMMSS")

    try:
        naive = datetime.strptime(
            date_text + time_text,
            "%Y%m%d%H%M%S",
        )
    except ValueError as exc:
        raise NormalizationError("invalid request date/cntr_tm combination") from exc

    return naive.replace(
        tzinfo=ZoneInfo("Asia/Seoul")
    ).isoformat()


def _load_request_context(record: Mapping[str, Any]) -> dict[str, Any]:
    raw = record.get("request_context_json")
    if isinstance(raw, str):
        value = json.loads(raw)
    elif isinstance(raw, Mapping):
        value = dict(raw)
    else:
        raise NormalizationError("request_context_json is missing")
    if not isinstance(value, dict):
        raise NormalizationError("request context must be an object")
    return value


def _load_payload(record: Mapping[str, Any]) -> dict[str, Any]:
    raw = record.get("payload_raw")
    if isinstance(raw, memoryview):
        raw = raw.tobytes()
    if isinstance(raw, bytearray):
        raw = bytes(raw)
    if isinstance(raw, bytes):
        value = json.loads(raw.decode("utf-8"))
    elif isinstance(raw, str):
        value = json.loads(raw)
    elif isinstance(raw, Mapping):
        value = dict(raw)
    else:
        raise NormalizationError("payload_raw is missing")
    if not isinstance(value, dict):
        raise NormalizationError("payload root must be an object")
    return value


def normalize_ka90005_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Expand one ka90005 Raw capture into PROGRAM_FLOW candidates."""

    if str(record.get("source_endpoint")) != "ka90005":
        raise NormalizationError("record source_endpoint must be ka90005")

    request_context = _load_request_context(record)
    payload = _load_payload(record)

    if payload.get("return_code") != 0:
        raise NormalizationError(
            f"provider return_code must be zero, got {payload.get('return_code')!r}"
        )

    rows = payload.get("prm_trde_trnsn")
    if not isinstance(rows, list):
        raise NormalizationError("prm_trde_trnsn must be a list")

    request_date = str(request_context.get("date", ""))
    mrkt_tp = str(request_context.get("mrkt_tp", ""))
    market = _MARKET_FROM_REQUEST.get(mrkt_tp)
    if market is None:
        raise NormalizationError(f"unsupported ka90005 mrkt_tp: {mrkt_tp!r}")

    normalized_clock = normalized_at or datetime.now(timezone.utc)
    normalized_iso = normalized_clock.isoformat()

    capture_id = str(record["capture_id"])
    collector_id = str(record["collector_id"])
    collector_sequence = int(record["collector_sequence"])
    store_sequence = int(record["store_sequence"])
    request_id = record.get("request_id")
    received_at = str(record["received_at"])

    candidates: list[dict[str, Any]] = []

    for row_index, raw_row in enumerate(rows):
        if not isinstance(raw_row, dict):
            raise NormalizationError(f"row {row_index}: row must be object")

        missing = sorted(field for field in _REQUIRED_FIELDS if field not in raw_row)
        if missing:
            raise NormalizationError(
                f"row {row_index}: missing required fields: {missing}"
            )

        parsed: dict[str, int] = {}
        transformations: list[str] = []
        for field in sorted(_INTEGER_FIELDS):
            value, transformation = _parse_integer(field, raw_row[field])
            parsed[field] = value
            if transformation:
                transformations.append(transformation)

        basis = _parse_optional_decimal("basis", raw_row["basis"])
        basis_missing = basis is None
        source_time = _derive_source_time(
            request_date=request_date,
            raw_time=raw_row["cntr_tm"],
        )

        canonical_payload = {
            "arbitrage": {
                "sell_amount": parsed["dfrt_trde_sel"] * _AMOUNT_NATIVE_TO_KRW,
                "buy_amount": parsed["dfrt_trde_buy"] * _AMOUNT_NATIVE_TO_KRW,
                "net_buy_amount": parsed["dfrt_trde_netprps"] * _AMOUNT_NATIVE_TO_KRW,
                "sell_quantity": parsed["dfrt_trde_sell_qty"] * _QUANTITY_NATIVE_TO_SHARE,
                "buy_quantity": parsed["dfrt_trde_buy_qty"] * _QUANTITY_NATIVE_TO_SHARE,
                "net_buy_quantity": parsed["dfrt_trde_netprps_qty"] * _QUANTITY_NATIVE_TO_SHARE,
            },
            "non_arbitrage": {
                "sell_amount": parsed["ndiffpro_trde_sel"] * _AMOUNT_NATIVE_TO_KRW,
                "buy_amount": parsed["ndiffpro_trde_buy"] * _AMOUNT_NATIVE_TO_KRW,
                "net_buy_amount": parsed["ndiffpro_trde_netprps"] * _AMOUNT_NATIVE_TO_KRW,
                "sell_quantity": parsed["ndiffpro_trde_sell_qty"] * _QUANTITY_NATIVE_TO_SHARE,
                "buy_quantity": parsed["ndiffpro_trde_buy_qty"] * _QUANTITY_NATIVE_TO_SHARE,
                "net_buy_quantity": parsed["ndiffpro_trde_netprps_qty"] * _QUANTITY_NATIVE_TO_SHARE,
            },
            "total": {
                "sell_amount": parsed["all_sel"] * _AMOUNT_NATIVE_TO_KRW,
                "buy_amount": parsed["all_buy"] * _AMOUNT_NATIVE_TO_KRW,
                "net_buy_amount": parsed["all_netprps"] * _AMOUNT_NATIVE_TO_KRW,
            },
            "context": {
                "kospi200_native": parsed["kospi200"],
                "kospi200_index_point": format(
                    Decimal(parsed["kospi200"]) / Decimal("100"),
                    ".2f",
                ),
                "basis": basis,
            },
            "native_unit_semantics": {
                "request_amt_qty_tp": str(request_context.get("amt_qty_tp")),
                "amount_scale": "VERIFIED_MILLION_KRW_TO_KRW_X1000000",
                "quantity_scale": "VERIFIED_1000_SHARE_TO_SHARE_X1000",
                "kospi200_scale": "VERIFIED_DIVIDE_100_INDEX_POINT",
                "kospi200_scale_evidence": "KA90005_NATIVE_112612_MATCHES_KA20001_1126.12",
                "basis_scale": "AS_REPORTED_DECIMAL_OPTIONAL_PREOPEN",
                "canonical_units": {
                    "money": "KRW",
                    "quantity": "SHARE",
                    "index": "INDEX_POINT",
                },
            },
            "source_consistency": {
                "provider_net_fields_are_not_recomputed": True,
                "arithmetic_residual_policy": "DIAGNOSTIC_ONLY",
            },
        }

        candidate = {
            "candidate_schema_version": "0.1",
            "normalizer_version": NORMALIZER_VERSION,
            "candidate_id": _stable_candidate_id(
                capture_id=capture_id,
                store_sequence=store_sequence,
                row_index=row_index,
            ),
            "source": "KIWOOM",
            "source_channel": "KIWOOM_REST",
            "source_endpoint": "ka90005",
            "transport": "REST",
            "event_type": "PROGRAM_FLOW",
            "asset_class": "KOREAN_MARKET",
            "symbol": None,
            "market": market,
            "source_time": source_time,
            "source_time_quality": "DERIVED_DATE",
            "received_at": received_at,
            "normalized_at": normalized_iso,
            "lineage": {
                "capture_id": capture_id,
                "collector_id": collector_id,
                "collector_sequence": collector_sequence,
                "request_id": request_id,
                "subscription_id": None,
                "row_index": row_index,
                "field_map_version": FIELD_MAP_VERSION,
                "collector_contract_version": COLLECTOR_CONTRACT_VERSION,
                "store_sequence": store_sequence,
            },
            "normalization": {
                "status": "OK",
                "parsed_fields": len(_INTEGER_FIELDS) + 1 + (0 if basis_missing else 1),
                "missing_fields": ["basis"] if basis_missing else [],
                "invalid_fields": [],
                "transformations": sorted(transformations),
                "notes": [
                    "Provider net fields preserved; no buy-minus-sell recomputation.",
                    "Official Kiwoom ka90005 response spec verifies amount fields as million KRW and quantity fields as 1000 shares.",
                    "Canonical conversion applied: million KRW -> KRW and 1000 shares -> SHARE.",
                    "KOSPI200 scale verified by independent ka20001 cross-API comparison: native / 100 = INDEX_POINT.",
                    "Production runtime 2026-09-28 verified that basis can be empty before the regular session; empty basis is preserved canonically as null/MISSING and is never synthesized.",
                    "Demo source_time is structurally derived but not wall-clock freshness evidence.",
                ],
            },
            "payload": canonical_payload,
        }
        candidates.append(candidate)

    return candidates
