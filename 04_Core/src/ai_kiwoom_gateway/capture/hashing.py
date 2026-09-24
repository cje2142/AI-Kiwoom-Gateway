"""Raw payload hashing helpers."""

from __future__ import annotations

import hashlib


def sha256_bytes(payload: bytes) -> str:
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("payload must be bytes-like")
    return hashlib.sha256(bytes(payload)).hexdigest()
