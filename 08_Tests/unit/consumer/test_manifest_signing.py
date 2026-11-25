from __future__ import annotations

import copy

import apsw
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestVerificationError,
    load_manifest_json,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity
from n2e_manifest_test_support import signed_manifest_for


pytestmark = pytest.mark.skipif(__import__("os").name != "nt", reason="Windows handle identity API")


def test_signed_writer_manifest_verifies_and_mints_identity(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    verified = verify_writer_manifest(manifest, pinned_public_keys={"test-key": public})
    assert isinstance(verified, VerifiedDatabaseIdentity)
    assert verified["database_name"] == "main"


@pytest.mark.parametrize("mutation", ["payload", "signature", "missing_signature"])
def test_manifest_tampering_and_missing_signature_are_rejected(tmp_path, mutation):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    changed = copy.deepcopy(manifest)
    if mutation == "payload":
        changed["writer_code_identity"] = "forged"
    elif mutation == "signature":
        changed["manifest_signature"]["signature"] = "A" * 88
    else:
        del changed["manifest_signature"]
    with pytest.raises(ManifestVerificationError):
        verify_writer_manifest(changed, pinned_public_keys={"test-key": public})


def test_wrong_and_revoked_public_key_are_rejected(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    wrong = Ed25519PrivateKey.generate().public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    with pytest.raises(ManifestVerificationError, match="verification failed"):
        verify_writer_manifest(manifest, pinned_public_keys={"test-key": wrong})
    with pytest.raises(ManifestVerificationError, match="revoked"):
        verify_writer_manifest(
            manifest,
            pinned_public_keys={"test-key": public},
            revoked_key_ids=frozenset({"test-key"}),
        )


def test_rotation_accepts_new_key_only_when_pinned(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    old_manifest, old_public, _ = signed_manifest_for(path, key_id="old")
    new_manifest, new_public, _ = signed_manifest_for(path, key_id="new")
    assert verify_writer_manifest(
        old_manifest, pinned_public_keys={"old": old_public, "new": new_public}
    )["identity_key"]
    assert verify_writer_manifest(
        new_manifest, pinned_public_keys={"old": old_public, "new": new_public}
    )["identity_key"]
    with pytest.raises(ManifestVerificationError, match="not pinned"):
        verify_writer_manifest(new_manifest, pinned_public_keys={"old": old_public})


def test_manifest_json_rejects_duplicate_keys():
    with pytest.raises(ManifestVerificationError, match="duplicate"):
        load_manifest_json('{"status":"safe","status":"forged"}')
