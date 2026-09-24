"""Raw-capture integrity helpers for offline replay validation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping

from ai_kiwoom_gateway.capture.hashing import sha256_bytes


@dataclass(frozen=True)
class RawIntegrityResult:
    payload_sha256: str
    payload_size_bytes: int
    semantic_sha256: str
    parsed_payload: Mapping[str, Any]


def canonical_json_sha256(payload: Any) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(canonical)


def verify_raw_payload(
    *,
    payload_raw: bytes,
    expected_sha256: str,
    expected_size_bytes: int,
) -> RawIntegrityResult:
    actual_size = len(payload_raw)
    if actual_size != expected_size_bytes:
        raise ValueError(
            f"payload size mismatch: stored={expected_size_bytes} actual={actual_size}"
        )

    actual_sha = sha256_bytes(payload_raw)
    if actual_sha != expected_sha256:
        raise ValueError(
            f"payload sha256 mismatch: stored={expected_sha256} actual={actual_sha}"
        )

    try:
        parsed_once = json.loads(payload_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("stored payload is not valid UTF-8 JSON") from exc

    canonical_sha_1 = canonical_json_sha256(parsed_once)

    # A second decode/encode cycle must preserve stable JSON semantics.
    roundtrip = json.loads(
        json.dumps(
            parsed_once,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    )
    canonical_sha_2 = canonical_json_sha256(roundtrip)
    if canonical_sha_1 != canonical_sha_2:
        raise ValueError("canonical JSON semantic hash is not deterministic")

    if not isinstance(parsed_once, dict):
        raise ValueError("ka90005 REST payload root must be an object")

    return RawIntegrityResult(
        payload_sha256=actual_sha,
        payload_size_bytes=actual_size,
        semantic_sha256=canonical_sha_1,
        parsed_payload=parsed_once,
    )
