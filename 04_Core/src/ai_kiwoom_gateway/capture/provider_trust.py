"""Trust policy for externally installed Writer ManifestSigner providers."""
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
    ManifestSignerProviderError,
    load_manifest_signer_provider,
    resolve_manifest_signer,
)

PROVIDER_CHALLENGE = (
    b"AI-KIWOOM-GATEWAY:WRITER-MANIFEST-PROVIDER-IDENTITY:v1:ed25519"
)


class ProviderTrustError(ManifestSignerProviderError):
    """The external Provider distribution or signing identity is not trusted."""


@dataclass(frozen=True)
class ApprovedProviderDistribution:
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
    """Hash installed Python files belonging to the Provider entry-point module."""
    eps = [
        ep for ep in dist.entry_points
        if ep.group == MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
    ]
    if len(eps) != 1:
        raise ProviderTrustError("approved Provider must expose exactly one Writer signer entry point")
    module_name = eps[0].value.partition(":")[0]
    module_parts = module_name.split(".")
    if not module_name or any(not part.isidentifier() for part in module_parts):
        raise ProviderTrustError("Provider entry point module path is invalid")
    top_level = module_parts[0]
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
    """Require exact installed distribution name, version and module-content hash."""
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
    if _normalized_distribution_name(actual_name) != _normalized_distribution_name(
        approved.distribution_name
    ):
        raise ProviderTrustError("installed Provider distribution name is not approved")
    if dist.version != approved.version:
        raise ProviderTrustError("installed Provider distribution version is not approved")
    if not hmac.compare_digest(
        _distribution_artifact_sha256(dist), approved.artifact_sha256
    ):
        raise ProviderTrustError("installed Provider artifact hash is not approved")
    return dist


def verify_signer_challenge(
    signer: ManifestSigner,
    *,
    approved_keys: Mapping[str, ApprovedSignerKey],
) -> None:
    """Prove the loaded Provider signer matches an independently pinned public key."""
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
    """Attest Provider installation and challenge its signer before Writer setup."""
    if not approved_keys:
        raise ProviderTrustError("at least one independently approved Writer signing key is required")
    dist = verify_provider_distribution(approved_provider)
    eps = [
        ep for ep in dist.entry_points
        if ep.group == MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
    ]
    if len(eps) != 1:
        raise ProviderTrustError("approved Provider must expose exactly one entry point")
    provider = load_manifest_signer_provider()
    # Verify the callable actually loaded by importlib.metadata is the approved
    # distribution's own entry point, not a different package's shadow entry.
    from importlib import metadata as importlib_metadata
    discovered = [
        ep for ep in importlib_metadata.entry_points(
            group=MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
        )
    ]
    if len(discovered) != 1:
        raise ProviderTrustError("exactly one Writer signer entry point must be installed")
    if discovered[0].dist is None:
        raise ProviderTrustError("Writer signer entry point has no owning distribution metadata")
    loaded_owner = discovered[0].dist
    if (
        _normalized_distribution_name(loaded_owner.metadata.get("Name", ""))
        != _normalized_distribution_name(approved_provider.distribution_name)
        or loaded_owner.version != approved_provider.version
    ):
        raise ProviderTrustError("loaded Writer signer entry point does not belong to the approved distribution")
    signer = resolve_manifest_signer(provider)
    verify_signer_challenge(signer, approved_keys=approved_keys)
    return signer
