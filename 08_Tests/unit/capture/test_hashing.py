import hashlib

from ai_kiwoom_gateway.capture.hashing import sha256_bytes


def test_sha256_bytes_matches_standard_library() -> None:
    payload = b'{"raw":"00123"}'
    assert sha256_bytes(payload) == hashlib.sha256(payload).hexdigest()
