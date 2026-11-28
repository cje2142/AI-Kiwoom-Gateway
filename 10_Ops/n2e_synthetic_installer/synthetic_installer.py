"""Synthetic-only pre-install verification prototype; never installs packages."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class SyntheticInstallerError(RuntimeError):
    """Synthetic pre-install verification failed closed."""


@dataclass(frozen=True, slots=True)
class SyntheticVerificationResult:
    status: str
    artifact_name: str
    artifact_sha256: str
    evidence_sha256: str
    verification_id: str


def canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    try:
        return json.dumps(
            payload, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise SyntheticInstallerError("evidence payload is not canonical JSON") from exc


def create_synthetic_wheel(path: Path) -> None:
    """Create a minimal wheel-shaped ZIP fixture that is never installed."""
    dist_info = "synthetic_provider-0.0.0.dist-info"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(
            f"{dist_info}/METADATA",
            "Metadata-Version: 2.1\nName: synthetic-provider\nVersion: 0.0.0\n",
        )
        archive.writestr(
            f"{dist_info}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: n2e-synthetic-test\n"
            "Root-Is-Purelib: true\nTag: py3-none-any\n",
        )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise SyntheticInstallerError("cannot read staged synthetic artifact") from exc
    return digest.hexdigest()


def verify_pre_install(
    staged_artifact: Path, *, private_key: Ed25519PrivateKey
) -> SyntheticVerificationResult:
    """Verify exact fixture bytes and signed evidence; stop before installation."""
    if not staged_artifact.is_file():
        raise SyntheticInstallerError("staged artifact does not exist")

    before = sha256_file(staged_artifact)
    if len(before) != 64 or any(c not in "0123456789abcdef" for c in before):
        raise SyntheticInstallerError("staged artifact digest is malformed")

    payload = {
        "schema_version": 1,
        "purpose": "SYNTHETIC_TEST_ONLY",
        "verification_id": str(uuid4()),
        "artifact_name": staged_artifact.name,
        "artifact_sha256": before,
        "source_id": "synthetic-fixture",
        "package_name": "synthetic-provider",
        "package_version": "0.0.0",
        "installation_action": "NONE",
    }
    canonical = canonical_json_bytes(payload)
    signature = private_key.sign(canonical)
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    try:
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical)
    except (InvalidSignature, ValueError) as exc:
        raise SyntheticInstallerError("synthetic evidence signature is invalid") from exc

    # Re-hash immediately before the explicit stop boundary (TOCTOU check).
    after = sha256_file(staged_artifact)
    if after != before:
        raise SyntheticInstallerError("staged artifact changed after initial verification")

    evidence = {
        "payload": payload,
        "signature_algorithm": "Ed25519",
        "signature": base64.b64encode(signature).decode("ascii"),
        "test_key_lifecycle": "EPHEMERAL_IN_MEMORY_ONLY",
        "status": "VERIFIED_PRE_INSTALL",
    }
    evidence_bytes = canonical_json_bytes(evidence)
    return SyntheticVerificationResult(
        status="VERIFIED_PRE_INSTALL",
        artifact_name=staged_artifact.name,
        artifact_sha256=before,
        evidence_sha256=hashlib.sha256(evidence_bytes).hexdigest(),
        verification_id=payload["verification_id"],
    )


def run_synthetic_demo() -> SyntheticVerificationResult:
    with tempfile.TemporaryDirectory(prefix="n2e-synthetic-installer-") as temp_dir:
        artifact = Path(temp_dir) / "synthetic_provider-0.0.0-py3-none-any.whl"
        create_synthetic_wheel(artifact)
        # Test key exists only in memory and is discarded with this process.
        ephemeral_test_key = Ed25519PrivateKey.generate()
        return verify_pre_install(artifact, private_key=ephemeral_test_key)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        result = run_synthetic_demo()
    except SyntheticInstallerError as exc:
        parser.exit(2, f"BLOCKED: {exc}\n")
    print(json.dumps({
        "status": result.status,
        "artifact_name": result.artifact_name,
        "artifact_sha256": result.artifact_sha256,
        "evidence_sha256": result.evidence_sha256,
        "verification_id": result.verification_id,
        "installation_performed": False,
        "provider_loaded": False,
        "test_key_persisted": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
