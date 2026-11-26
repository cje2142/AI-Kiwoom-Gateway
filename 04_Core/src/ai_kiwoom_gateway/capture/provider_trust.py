"""Trust policy for externally installed Writer ManifestSigner providers.

This module validates package distribution identity and proves that the
provider's signer corresponds to an independently pinned Ed25519 public key.
It never provisions, loads, exports, or persists private key material.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from importlib import metadata
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
    ManifestSigner,
    ManifestSignerProvider,
    ManifestSignerProviderError,
    load_manifest_signer_provider,
    resolve_manifest_signer,
)

PROVIDER_CHALLENGE_DOMAIN = b"AI-KIWOOM-GATEWAY:WRITER-MANIFEST-PROVIDER-IDENTITY:v1:"
PROVIDER_CHALLENGE = PROVIDER_CHALLENGE_DOMAIN + b"ed25519"


class ProviderTrustError(ManifestSignerProviderError):
    """The external Provider distribution or signing identity is not trusted."""


@dataclass(frozen=True)
class ApprovedProviderDistribution:
    """Immutable allow-list entry for one reviewed Provider distribution."""

    distribution_name: str
    version: str
    artifact_sha256: str

    def __post_init__(self) -> None:
        if not self.distribution_name.strip() or not self.version.strip():
            raise ValueError("approved Provider distribution name and version are required")
        if (
            len(self.artifact_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.artifact_sha256)
        ):
            raise ValueError("approved Provider artifact SHA-256 must be lowercase hex")


@dataclass(frozen=True)
class ApprovedSignerKey:
    """Independent Consumer-approved signer identity."""

    key_id: str
    public_key_bytes: bytes
    public_key_sha256: str

    def __post_init__(self) -> None:
        if not self.key_id.strip():
            raise ValueError("approved signer key id is required")
        if len(self.public_key_bytes) != 32:
            raise ValueError("approved Ed25519 public key must be exactly 32 bytes")
        actual = hashlib.sha256(self.public_key_bytes).hexdigest()
        if not hmac.compare_digest(actual, self.public_key_sha256):
            raise ValueError("approved public key fingerprint does not match its bytes")


def _normalized_distribution_name(value: str) -> str:
    return value.lower().replace("_", "-").replace(".", "-")


def _distribution_artifact_sha256(dist: metadata.Distribution) -> str:
    """Hash the installed Provider entry-point module, not a guessed wheel path.

    The caller's allow-list must be produced by the approved wheel intake
    process and bind this installed module hash to the reviewed release record.
    """
    entry_points = [
        ep for ep in dist.entry_points
        if ep.group == MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
    ]
    if len(entry_points) != 1:
        raise ProviderTrustError(
            "approved Provider distribution must expose exactly one Writer signer entry point"
        )
    module_name = entry_points[0].value.partition(":")[0]
    if not module_name or not module_name.isidentifier():
        raise ProviderTrustError("Provider entry point module path is invalid")
    top_level = module_name.split(".", 1)[0]
    package_files = dist.files
    if package_files is None:
        raise ProviderTrustError("Provider distribution has no verifiable installed file list")
    matches = []
    for file in package_files:
        parts = file.parts
        if parts and (parts[0] == top_level or parts[0] == top_level + ".py"):
            matches.append(file)
    if not matches:
        raise ProviderTrustError("Provider installed module files could not be identified")
    digest = hashlib.sha256()
    for file in sorted(matches, key=lambda item: str(item).replace("\\", "/")):
        path = dist.locate_file(file)
        if not path.is_file():
            raise ProviderTrustError("Provider installed file is missing")
        digest.update(str(file).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def verify_provider_distribution(
    approved: ApprovedProviderDistribution,
    *,
    distributions: Mapping[str, metadata.Distribution] | None = None,
) -> metadata.Distribution:
    """Require exact installed distribution name, version and approved file hash."""
    try:
        dist = (
            distributions.get(approved.distribution_name)
            if distributions is not None
            else metadata.distribution(approved.distribution_name)
        )
    except metadata.PackageNotFoundError as exc:
        raise ProviderTrustError("approved Writer signer Provider distribution is not installed") from exc
    if dist is None:
        raise ProviderTrustError("approved Writer signer Provider distribution is not installed")

    actual_name = dist.metadata.get("Name", "")
    actual_version = dist.version
    if _normalized_distribution_name(actual_name) != _normalized_distribution_name(
        approved.distribution_name
    ):
        raise ProviderTrustError("installed Provider distribution name is not approved")
    if actual_version != approved.version:
        raise ProviderTrustError("installed Provider distribution version is not approved")
    actual_hash = _distribution_artifact_sha256(dist)
    if not hmac.compare_digest(actual_hash, approved.artifact_sha256):
        raise ProviderTrustError("installed Provider artifact hash is not approved")
    return dist


def verify_signer_challenge(
    signer: ManifestSigner,
    *,
    approved_keys: Mapping[str, ApprovedSignerKey],
) -> None:
    """Prove the Provider signer matches an independently pinned public key."""
    key_id = getattr(signer, "key_id", None)
    if not isinstance(key_id, str) or not key_id:
        raise ProviderTrustError("Provider signer key id is missing")
    approved = approved_keys.get(key_id)
    if approved is None:
        raise ProviderTrustError("Provider signer key id is not independently approved")
    try:
        signature = signer.sign(PROVIDER_CHALLENGE)
    except Exception as exc:
        raise ProviderTrustError("Provider signer challenge operation failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise ProviderTrustError("Provider signer challenge did not return a 64-byte Ed25519 signature")
    try:
        Ed25519PublicKey.from_public_bytes(approved.public_key_bytes).verify(
            signature, PROVIDER_CHALLENGE
        )
    except (InvalidSignature, ValueError) as exc:
        raise ProviderTrustError(
            "Provider signer challenge does not match the independently pinned public key"
        ) from exc


def load_trusted_manifest_signer(
    *,
    approved_provider: ApprovedProviderDistribution,
    approved_keys: Mapping[str, ApprovedSignerKey],
) -> ManifestSigner:
    """Load, attest and challenge the single Provider before side-effectful setup."""
    if not approved_keys:
        raise ProviderTrustError("at least one independently approved Writer signing key is required")
    dist = verify_provider_distribution(approved_provider)
    provider = load_manifest_signer_provider()
    # Ensure the entry point resolved by global metadata belongs to the exact
    # distribution that was allow-listed above.
    expected_name = _normalized_distribution_name(approved_provider.distribution_name)
    loaded_entries = [
        ep for ep in dist.entry_points
        if ep.group == MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
    ]
    if len(loaded_entries) != 1:
        raise ProviderTrustError("approved Provider must expose exactly one entry point")
    signer = resolve_manifest_signer(provider)
    verify_signer_challenge(signer, approved_keys=approved_keys)
    return signer
