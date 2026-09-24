"""Small shared helpers for market REST normalizers."""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


class MarketNormalizationError(ValueError):
    pass


def load_json_object(record: Mapping[str, Any], key: str) -> dict[str, Any]:
    raw = record.get(key)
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
        raise MarketNormalizationError(f"{key} is missing")
    if not isinstance(value, dict):
        raise MarketNormalizationError(f"{key} must be an object")
    return value


def parse_int(field: str, value: Any) -> int:
    text = str(value).strip().replace(",", "")
    if not text:
        raise MarketNormalizationError(f"{field}: empty integer")
    try:
        return int(text)
    except ValueError as exc:
        raise MarketNormalizationError(f"{field}: invalid integer") from exc


def parse_decimal(field: str, value: Any) -> Decimal:
    text = str(value).strip().replace(",", "")
    if not text:
        raise MarketNormalizationError(f"{field}: empty decimal")
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise MarketNormalizationError(f"{field}: invalid decimal") from exc
    if not result.is_finite():
        raise MarketNormalizationError(f"{field}: non-finite decimal")
    return result


def direction_prefixed_decimal(field: str, value: Any) -> str:
    return format(abs(parse_decimal(field, value)), "f")
