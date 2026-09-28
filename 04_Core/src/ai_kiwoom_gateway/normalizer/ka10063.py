"""Deterministic ka10063 STOCK_INVESTOR_FLOW normalizer.

Raw bytes remain immutable Source Truth. This module performs only
spec-verified field/unit conversion plus narrowly documented sign parsing.
It does not infer participant identity from response rows.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


NORMALIZER_VERSION = "ka10063-0.1.1"
FIELD_MAP_VERSION = "0.1"
COLLECTOR_CONTRACT_VERSION = "0.1"

_AMOUNT_NATIVE_TO_KRW = 1_000_000

# Official ka10063 response example directly shows double-minus lexical forms
# for these quantity fields.
_OFFICIAL_EXAMPLE_DOUBLE_SIGN_FIELDS = {
    "netprps_qty",
    "prev_pot_netprps_qty",
    "sell_qty",
}

# Production read-only runtime evidence on 2026-09-28 observed these additional
# fields using the same lexical form. The interpretation --N -> -N was validated
# against 800 rows: all quantity identities were exact and all amount identities
# reconciled within +/-1 native million-KRW unit (rounding boundary).
_PRODUCTION_VALIDATED_DOUBLE_SIGN_FIELDS = {
    "netprps_amt",
    "prev_netprps_amt",
    "sell_amt",
    "netprps_amt_irds",
    "netprps_irds",
}

_DOUBLE_SIGN_FIELDS = (
    _OFFICIAL_EXAMPLE_DOUBLE_SIGN_FIELDS
    | _PRODUCTION_VALIDATED_DOUBLE_SIGN_FIELDS
)

_INTEGER_FIELDS = {
    "cur_prc",
    "pred_pre",
    "acc_trde_qty",
    "netprps_amt",
    "prev_netprps_amt",
    "buy_amt",
    "netprps_amt_irds",
    "buy_amt_irds",
    "sell_amt",
    "sell_amt_irds",
    "netprps_qty",
    "prev_pot_netprps_qty",
    "netprps_irds",
    "buy_qty",
    "buy_qty_irds",
    "sell_qty",
    "sell_qty_irds",
}

_REQUIRED_FIELDS = {
    "stk_cd",
    "stk_nm",
    "cur_prc",
    "pre_sig",
    "pred_pre",
    "flu_rt",
    "acc_trde_qty",
    "netprps_qty",
    "prev_pot_netprps_qty",
    "netprps_irds",
    "buy_qty",
    "buy_qty_irds",
    "sell_qty",
    "sell_qty_irds",
}

_OPTIONAL_AMOUNT_FIELDS = {
    "netprps_amt",
    "prev_netprps_amt",
    "buy_amt",
    "netprps_amt_irds",
    "buy_amt_irds",
    "sell_amt",
    "sell_amt_irds",
}

_MARKET_FROM_REQUEST = {
    "000": "ALL",
    "001": "KOSPI",
    "101": "KOSDAQ",
}

_PARTICIPANT_FROM_REQUEST = {
    "0": "INSURANCE",
    "1": "INVESTMENT_TRUST",
    "2": "BANK",
    "3": "PENSION_FUND",
    "4": "STATE",
    "5": "OTHER_CORPORATION",
    "6": "FOREIGN",
    "7": "INSTITUTION_TOTAL",
}


class NormalizationError(ValueError):
    pass


def _stable_candidate_id(
    *,
    capture_id: str,
    store_sequence: int,
    row_index: int,
    participant_code: str,
) -> str:
    material = (
        f"{capture_id}|{store_sequence}|{row_index}|"
        f"ka10063|STOCK_INVESTOR_FLOW|{participant_code}|{NORMALIZER_VERSION}"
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
        if field in _OFFICIAL_EXAMPLE_DOUBLE_SIGN_FIELDS:
            evidence = "official_example"
        else:
            evidence = "production_runtime_20260928"
        transformation = f"{field}:{evidence}_double_minus_to_negative"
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


def normalize_ka10063_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    if str(record.get("source_endpoint")) != "ka10063":
        raise NormalizationError("record source_endpoint must be ka10063")

    request_context = _load_request_context(record)
    payload = _load_payload(record)

    if payload.get("return_code") != 0:
        raise NormalizationError(
            f"provider return_code must be zero, got {payload.get('return_code')!r}"
        )

    rows = payload.get("opmr_invsr_trde")
    if not isinstance(rows, list):
        raise NormalizationError("opmr_invsr_trde must be a list")

    mrkt_tp = str(request_context.get("mrkt_tp", ""))
    market = _MARKET_FROM_REQUEST.get(mrkt_tp)
    if market is None:
        raise NormalizationError(f"unsupported ka10063 mrkt_tp: {mrkt_tp!r}")

    participant_code = str(request_context.get("invsr", ""))
    participant_type = _PARTICIPANT_FROM_REQUEST.get(participant_code)
    if participant_type is None:
        raise NormalizationError(
            f"unsupported ka10063 investor code: {participant_code!r}"
        )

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
            if field not in raw_row:
                continue
            value, transformation = _parse_integer(field, raw_row[field])
            parsed[field] = value
            if transformation:
                transformations.append(transformation)

        change_pct = _parse_decimal("flu_rt", raw_row["flu_rt"])

        symbol = str(raw_row["stk_cd"]).strip()
        if not symbol:
            raise NormalizationError(f"row {row_index}: empty stk_cd")

        amount_present = all(field in parsed for field in _OPTIONAL_AMOUNT_FIELDS)

        flow: dict[str, Any] = {
            "net_buy_quantity": parsed["netprps_qty"],
            "previous_net_buy_quantity": parsed["prev_pot_netprps_qty"],
            "net_buy_quantity_change": parsed["netprps_irds"],
            "buy_quantity": parsed["buy_qty"],
            "buy_quantity_change": parsed["buy_qty_irds"],
            "sell_quantity": parsed["sell_qty"],
            "sell_quantity_change": parsed["sell_qty_irds"],
        }

        if amount_present:
            flow.update(
                {
                    "net_buy_amount": parsed["netprps_amt"] * _AMOUNT_NATIVE_TO_KRW,
                    "previous_net_buy_amount": parsed["prev_netprps_amt"] * _AMOUNT_NATIVE_TO_KRW,
                    "buy_amount": parsed["buy_amt"] * _AMOUNT_NATIVE_TO_KRW,
                    "net_buy_amount_change": parsed["netprps_amt_irds"] * _AMOUNT_NATIVE_TO_KRW,
                    "buy_amount_change": parsed["buy_amt_irds"] * _AMOUNT_NATIVE_TO_KRW,
                    "sell_amount": parsed["sell_amt"] * _AMOUNT_NATIVE_TO_KRW,
                    "sell_amount_change": parsed["sell_amt_irds"] * _AMOUNT_NATIVE_TO_KRW,
                }
            )
        else:
            flow.update(
                {
                    "net_buy_amount": None,
                    "previous_net_buy_amount": None,
                    "buy_amount": None,
                    "net_buy_amount_change": None,
                    "buy_amount_change": None,
                    "sell_amount": None,
                    "sell_amount_change": None,
                }
            )

        canonical_payload = {
            "participant": {
                "source_code": participant_code,
                "canonical_type": participant_type,
            },
            "quote": {
                "current_price_native_signed_krw": parsed["cur_prc"],
                "current_price_krw": abs(parsed["cur_prc"]),
                "previous_sign_code": str(raw_row["pre_sig"]).strip(),
                "previous_difference_krw": parsed["pred_pre"],
                "change_pct": change_pct,
                "price_sign_semantics": "VERIFIED_DIRECTIONAL_PREFIX_ABSOLUTE_PRICE_20260928",
            },
            "market": {
                "cumulative_volume_share": parsed["acc_trde_qty"],
            },
            "flow": flow,
            "native_unit_semantics": {
                "amount_scale": (
                    "VERIFIED_MILLION_KRW_TO_KRW_X1000000"
                    if amount_present
                    else "NOT_PRESENT_IN_SOURCE_ROW"
                ),
                "quantity_scale": "VERIFIED_ONE_SHARE_TO_SHARE",
                "price_scale": "VERIFIED_ONE_KRW_DIRECTIONAL_PREFIX_TO_ABSOLUTE_PRICE",
                "percentage_scale": "AS_REPORTED_PERCENT",
                "canonical_units": {
                    "money": "KRW",
                    "quantity": "SHARE",
                    "percentage": "PERCENT",
                },
            },
        }

        notes = [
            "Participant identity comes from request context and is never inferred from response values.",
            "ka10063 response has no source timestamp; source_time remains null/MISSING.",
            "Official spec verifies amount fields as million KRW and quantity fields as one share.",
            "Production runtime 2026-09-28 verified cur_prc sign as a direction prefix; current_price_krw uses abs(cur_prc) while the native signed value is preserved.",
        ]
        if not amount_present:
            notes.append(
                "Amount field family is absent from this row; quantity flow remains normalized without synthesizing missing amounts."
            )

        transformations.append(
            "cur_prc:production_runtime_20260928_direction_prefix_to_absolute_price"
        )

        candidate = {
            "candidate_schema_version": "0.1",
            "normalizer_version": NORMALIZER_VERSION,
            "candidate_id": _stable_candidate_id(
                capture_id=capture_id,
                store_sequence=store_sequence,
                row_index=row_index,
                participant_code=participant_code,
            ),
            "source": "KIWOOM",
            "source_channel": "KIWOOM_REST",
            "source_endpoint": "ka10063",
            "transport": "REST",
            "event_type": "STOCK_INVESTOR_FLOW",
            "asset_class": "KOREAN_EQUITY",
            "symbol": symbol,
            "market": market,
            "source_time": None,
            "source_time_quality": "MISSING",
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
                "parsed_fields": len(parsed) + 1,
                "missing_fields": sorted(
                    field for field in _OPTIONAL_AMOUNT_FIELDS if field not in raw_row
                ),
                "invalid_fields": [],
                "transformations": sorted(transformations),
                "notes": notes,
            },
            "payload": canonical_payload,
        }
        candidates.append(candidate)

    return candidates
