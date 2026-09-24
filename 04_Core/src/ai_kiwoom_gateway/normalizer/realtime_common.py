"""Shared deterministic helpers for Kiwoom 0B/0D realtime normalization."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping
from zoneinfo import ZoneInfo


SEOUL = ZoneInfo("Asia/Seoul")
FIELD_MAP_VERSION = "0.1"
COLLECTOR_CONTRACT_VERSION = "0.1"


class RealtimeNormalizationError(ValueError):
    pass


def stable_candidate_id(
    *,
    capture_id: str,
    store_sequence: int,
    source_endpoint: str,
    event_type: str,
    normalizer_version: str,
) -> str:
    material = (
        f"{capture_id}|{store_sequence}|{source_endpoint}|"
        f"{event_type}|{normalizer_version}"
    ).encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def load_native_entry(record: Mapping[str, Any], *, endpoint: str) -> dict[str, Any]:
    raw: Any
    if "payload_raw_utf8" in record:
        raw = record["payload_raw_utf8"]
    else:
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
        raise RealtimeNormalizationError("realtime payload is missing")

    if not isinstance(value, dict):
        raise RealtimeNormalizationError("realtime native entry must be an object")
    if str(value.get("type", "")).strip() != endpoint:
        raise RealtimeNormalizationError(
            f"realtime entry type must be {endpoint}"
        )
    if not str(value.get("item", "")).strip():
        raise RealtimeNormalizationError("realtime entry item is required")
    if not isinstance(value.get("values"), Mapping):
        raise RealtimeNormalizationError("realtime entry values must be an object")
    return value


def parse_received_at(record: Mapping[str, Any]) -> datetime:
    raw = str(record.get("received_at", ""))
    if not raw:
        raise RealtimeNormalizationError("received_at is required")
    try:
        value = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise RealtimeNormalizationError("received_at is invalid") from exc
    if value.tzinfo is None:
        raise RealtimeNormalizationError("received_at must be timezone-aware")
    return value


def derive_source_time(*, hhmmss: Any, received_at: datetime) -> datetime:
    raw = str(hhmmss).strip()
    if len(raw) != 6 or not raw.isdigit():
        raise RealtimeNormalizationError("source time must be HHMMSS")
    local_received = received_at.astimezone(SEOUL)
    try:
        return datetime.strptime(
            local_received.strftime("%Y%m%d") + raw,
            "%Y%m%d%H%M%S",
        ).replace(tzinfo=SEOUL)
    except ValueError as exc:
        raise RealtimeNormalizationError("source time is invalid") from exc


def canonical_symbol(raw_symbol: str) -> tuple[str, str, str | None]:
    symbol = raw_symbol.strip()
    if symbol.endswith("_NX"):
        return symbol[:-3], "NXT", "symbol:verified_NXT_suffix_removed"
    if symbol.endswith("_AL"):
        return symbol[:-3], "SOR", "symbol:verified_SOR_suffix_removed"
    return symbol, "KRX", None


def parse_int(field: str, value: Any) -> int:
    text = str(value).strip().replace(",", "")
    if not text:
        raise RealtimeNormalizationError(f"{field}: empty integer")
    if text[0] in "+-":
        digits = text[1:]
        if not digits.isdigit():
            raise RealtimeNormalizationError(f"{field}: invalid signed integer")
        return int(text)
    if not text.isdigit():
        raise RealtimeNormalizationError(f"{field}: invalid integer")
    return int(text)


def optional_int(field: str, values: Mapping[str, Any]) -> int | None:
    if field not in values or values[field] in (None, ""):
        return None
    return parse_int(field, values[field])


def parse_decimal(field: str, value: Any) -> str:
    text = str(value).strip().replace(",", "")
    if not text:
        raise RealtimeNormalizationError(f"{field}: empty decimal")
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise RealtimeNormalizationError(f"{field}: invalid decimal") from exc
    if not result.is_finite():
        raise RealtimeNormalizationError(f"{field}: non-finite decimal")
    return format(result, "f")


def optional_decimal(field: str, values: Mapping[str, Any]) -> str | None:
    if field not in values or values[field] in (None, ""):
        return None
    return parse_decimal(field, values[field])


def lineage(record: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "capture_id": str(record["capture_id"]),
        "collector_id": str(record["collector_id"]),
        "collector_sequence": int(record["collector_sequence"]),
        "request_id": record.get("request_id"),
        "subscription_id": record.get("subscription_id"),
        "row_index": None,
        "field_map_version": FIELD_MAP_VERSION,
        "collector_contract_version": COLLECTOR_CONTRACT_VERSION,
        "store_sequence": int(record["store_sequence"]),
    }
