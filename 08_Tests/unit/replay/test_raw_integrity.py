import json

import pytest

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.replay.raw_integrity import (
    canonical_json_sha256,
    verify_raw_payload,
)


def test_verify_raw_payload_checks_bytes_and_determinism() -> None:
    payload = {
        "prm_trde_trnsn": [
            {
                "cntr_tm": "200500",
                "all_netprps": "--673427",
            }
        ],
        "return_code": 0,
    }
    raw = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    result = verify_raw_payload(
        payload_raw=raw,
        expected_sha256=sha256_bytes(raw),
        expected_size_bytes=len(raw),
    )

    assert result.payload_sha256 == sha256_bytes(raw)
    assert result.semantic_sha256 == canonical_json_sha256(payload)
    assert result.parsed_payload["return_code"] == 0


def test_verify_raw_payload_rejects_hash_mismatch() -> None:
    raw = b'{"return_code":0}'
    with pytest.raises(ValueError, match="sha256 mismatch"):
        verify_raw_payload(
            payload_raw=raw,
            expected_sha256="0" * 64,
            expected_size_bytes=len(raw),
        )
