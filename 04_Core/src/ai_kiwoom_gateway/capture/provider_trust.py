from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from importlib import metadata
from pathlib import PurePosixPath
from typing import Mapping

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    MANIFEST_SIGNER_PROVIDER_ENTRY_POINT,
    ManifestSigner,
    ManifestSignerProviderError,
    resolve_manifest_signer,
)

PROVIDER_CHALLENGE = b"AI-KIWOOM-GATEWAY:WRITER-MANIFEST-PROVIDER-IDENTITY:v1:ed25519"


class ProviderTrustError(ManifestSignerProviderError):
    """The installed signer Provider or active signing key is not trusted."""


@dataclass(frozen=True)
class ApprovedProviderDistribution:
    distribution_name: str
    version: str
    installed_module_sha256: str

    def __post_init__(self) -> None:
        if not self.distribution_name.strip() or not self.version.strip():
            raise ValueError("approved Provider distribution name and version are required")
        if (
            len(self.installed_module_sha256) != 64
            or any(c not in "0123456789abcdef" for c in self.installed_module_sha256)
        ):
            raise ValueError("installed Provider module SHA-256 must be lowercase hex")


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
            raise ValueError("approved public-key fingerprint does not match public-key bytes")


def _normalize_name(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def _provider_entry_point(dist: metadata.Distribution) -> metadata.EntryPoint:
    entries = [
        ep for ep in dist.entry_points
        if ep.group == MANIFEST_SIGNER_PROVIDER_ENTRY_POINT
    ]
    if len(entries) != 1:
        raise ProviderTrustError("approved Provider must expose exactly one signer entry point")
    return entries[0]


def _entry_point_module_name(entry_point: metadata.EntryPoint) -> str:
    module_name = entry_point.value.partition(":")[0].strip()
    parts = module_name.split(".")
    if not module_name or any(not part.isidentifier() for part in parts):
        raise ProviderTrustError("Provider entry point module path is invalid")
    return module_name


def _distribution_identity(dist: metadata.Distribution) -> tuple[str, str, str]:
    """Return normalized name, version and installation metadata location."""
    name = _normalize_name(dist.metadata.get("Name", ""))
    version = dist.version
    # Installed wheel distributions normally expose the .dist-info metadata
    # directory via _path. Require it when comparing two metadata objects;
    # name/version alone cannot distinguish duplicate installations.
    location = str(getattr(dist, "_path", "") or "")
    if not name or not version or not location:
        raise ProviderTrustError("Provider distribution installation identity is unavailable")
    return name, version, location


def installed_provider_module_sha256(
    dist: metadata.Distribution,
    *,
    entry_point: metadata.EntryPoint | None = None,
) -> str:
    """Hash installed files for the exact Entry Point target module.

    This is an installed-module digest, not a wheel archive hash or publisher
    provenance statement. The module package must be represented in the
    distribution's installed-file inventory.
    """
    selected_entry = entry_point or _provider_entry_point(dist)
    module_name = _entry_point_module_name(selected_entry)
    module_parts = module_name.split(".")
    top_level = module_parts[0]

    files = dist.files
    if files is None:
        raise ProviderTrustError("Provider distribution file inventory is unavailable")

    # Hash only the top-level package/module that contains the exact Entry
    # Point target, including its descendants, rather than inferring another
    # target from a separately enumerated Entry Point.
    selected = [
        item for item in files
        if item.parts and (
            item.parts[0] == top_level or item.parts[0] == top_level + ".py"
        )
    ]
    if not selected:
        raise ProviderTrustError("Provider module files were not found in distribution inventory")

    digest = hashlib.sha256()
    normalized_entries: set[str] = set()
    for item in sorted(selected, key=lambda value: str(value).replace("\\", "/")):
        relative = str(item).replace("\\", "/")
        if relative in normalized_entries:
            raise ProviderTrustError("Provider distribution contains ambiguous installed file paths")
        normalized_entries.add(relative)
        path = dist.locate_file(item)
        if not path.is_file():
            raise ProviderTrustError("an installed Provider module file is missing")
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def verify_provider_distribution(
    approved: ApprovedProviderDistribution,
    *,
    distribution: metadata.Distribution | None = None,
    entry_point: metadata.EntryPoint | None = None,
) -> metadata.Distribution:
    try:
        dist = distribution or metadata.distribution(approved.distribution_name)
    except metadata.PackageNotFoundError as exc:
        raise ProviderTrustError("approved Writer signer Provider is not installed") from exc
    if _normalize_name(dist.metadata.get("Name", "")) != _normalize_name(approved.distribution_name):
        raise ProviderTrustError("installed Provider distribution name is not approved")
    if dist.version != approved.version:
        raise ProviderTrustError("installed Provider version is not approved")
    selected_entry = entry_point or _provider_entry_point(dist)
    actual_digest = installed_provider_module_sha256(dist, entry_point=selected_entry)
    if not hmac.compare_digest(actual_digest, approved.installed_module_sha256):
        raise ProviderTrustError("installed Provider module digest is not approved")
    return dist


def verify_signer_challenge(
    signer: ManifestSigner,
    *,
    approved_keys: Mapping[str, ApprovedSignerKey],
) -> None:
    key_id = getattr(signer, "key_id", None)
    if not isinstance(key_id, str) or not key_id:
        raise ProviderTrustError("Provider signer Key ID is missing")
    approved = approved_keys.get(key_id)
    if approved is None:
        raise ProviderTrustError("Provider signer Key ID is not independently pinned")
    try:
        signature = signer.sign(PROVIDER_CHALLENGE)
    except Exception as exc:
        raise ProviderTrustError("Provider signer Challenge failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise ProviderTrustError("Provider Challenge signature must be exactly 64 bytes")
    try:
        Ed25519PublicKey.from_public_bytes(approved.public_key_bytes).verify(
            signature, PROVIDER_CHALLENGE
        )
    except (InvalidSignature, ValueError) as exc:
        raise ProviderTrustError(
            "Provider signer does not match the independently pinned public key"
        ) from exc


def _approved_provider_entry_point(
    approved: ApprovedProviderDistribution,
) -> tuple[metadata.Distribution, metadata.EntryPoint]:
    """Resolve one Entry Point and bind its owner and target before loading code."""
    entries = list(metadata.entry_points(group=MANIFEST_SIGNER_PROVIDER_ENTRY_POINT))
    if len(entries) != 1:
        raise ProviderTrustError("exactly one Writer signer entry point must be installed")

    entry_point = entries[0]
    owner = getattr(entry_point, "dist", None)
    if owner is None:
        raise ProviderTrustError("Writer signer entry point has no owning distribution metadata")

    dist = verify_provider_distribution(
        approved,
        distribution=owner,
        entry_point=entry_point,
    )

    # Independently resolve the approved distribution name and compare the
    # metadata installation identity, not just normalized name/version.
    try:
        resolved = metadata.distribution(approved.distribution_name)
    except metadata.PackageNotFoundError as exc:
        raise ProviderTrustError("approved Writer signer Provider is not installed") from exc
    if _distribution_identity(owner) != _distribution_identity(resolved):
        raise ProviderTrustError("Writer signer Entry Point owner is not the resolved approved installation")

    # The owner inventory must expose the exact Entry Point observed globally.
    owner_entry = _provider_entry_point(owner)
    if owner_entry.name != entry_point.name or owner_entry.value != entry_point.value:
        raise ProviderTrustError("Writer signer Entry Point metadata changed during preflight")

    # Recheck digest against the globally discovered target and same owner.
    verify_provider_distribution(approved, distribution=owner, entry_point=entry_point)
    return dist, entry_point


def load_trusted_manifest_signer(
    *,
    approved_provider: ApprovedProviderDistribution,
    approved_keys: Mapping[str, ApprovedSignerKey],
) -> ManifestSigner:
    """Preflight distribution, Entry Point owner, target and digest before import."""
    if not approved_keys:
        raise ProviderTrustError("no independently pinned Writer public keys were configured")

    _dist, entry_point = _approved_provider_entry_point(approved_provider)

    # This is the first point at which Provider code is imported/executed.
    try:
        factory = entry_point.load()
        if not callable(factory):
            raise TypeError("provider entry point is not a factory")
        provider = factory()
    except Exception as exc:
        raise ProviderTrustError("trusted Writer signer Provider could not be created") from exc

    if not callable(getattr(provider, "get_manifest_signer", None)):
        raise ProviderTrustError("Writer signer Provider has an invalid interface")

    signer = resolve_manifest_signer(provider)
    verify_signer_challenge(signer, approved_keys=approved_keys)
    return signer
