"""Shared helpers for OpenAPI+ KOSPI200 futures normalization."""

from __future__ import annotations

import json
from typing import Any, Mapping

from ai_kiwoom_gateway.normalizer.realtime_common import (
    RealtimeNormalizationError,
)


def load_openapi_futures_native(
    record: Mapping[str, Any],
    *,
    endpoint: str,
    native_event_type: str,
) -> dict[str, Any]:
    if str(record.get("source_endpoint")) != endpoint:
        raise RealtimeNormalizationError(
            f"record source_endpoint must be {endpoint}"
        )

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
        raise RealtimeNormalizationError("OpenAPI futures payload is missing")

    if not isinstance(value, dict):
        raise RealtimeNormalizationError("OpenAPI futures payload must be object")
    if str(value.get("event_type", "")) != native_event_type:
        raise RealtimeNormalizationError(
            f"native event_type must be {native_event_type}"
        )
    if not str(value.get("symbol", "")).strip():
        raise RealtimeNormalizationError("OpenAPI futures symbol is required")
    if not isinstance(value.get("fields"), Mapping):
        raise RealtimeNormalizationError("OpenAPI futures fields must be object")
    if value.get("execution_enabled") is not False:
        raise RealtimeNormalizationError(
            "OpenAPI futures execution boundary violation"
        )
    return value
