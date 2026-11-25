"""Ephemeral signing helpers for N2-E synthetic tests only."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import apsw
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    Ed25519ManifestSigner,
    sign_writer_manifest,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.storage.sqlite_identity import sqlite_main_file_identity


def signed_manifest_for(path: Path, key: Ed25519PrivateKey | None = None, key_id: str = "test-key"):
    """Create a synthetic signed manifest using an ephemeral key."""
    connection = apsw.Connection(str(path))
    try:
        identity = sqlite_main_file_identity(connection)
    finally:
        connection.close()
    key = key or Ed25519PrivateKey.generate()
    public_bytes = key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "manifest_schema_version": 1,
        "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "direct_runtime_auto_promotion": False,
        "session_id": "synthetic-session",
        "capture_date_kst": "20261126",
        "created_at": now,
        "db_path": identity["database_path"],
        "database_identity": identity,
        "writer_code_identity": "synthetic-test-build",
        "payload_content_readback": False,
        "captures": [{"capture_id": "synthetic-capture", "store_sequence": 1}],
    }
    signed = sign_writer_manifest(payload, Ed25519ManifestSigner(key_id, key))
    return signed, public_bytes, key


def verified_identity_for(path: Path):
    signed, public_bytes, _ = signed_manifest_for(path)
    return verify_writer_manifest(signed, pinned_public_keys={"test-key": public_bytes})
