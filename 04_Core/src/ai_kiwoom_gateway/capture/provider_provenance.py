"""Provider artifact provenance contracts for the Writer signer Entry Point.

The runtime validates installed distribution metadata and delegates artifact
attestation authentication to a deployment-owned verifier. Installed package
metadata is not treated as a trust root and is not a substitute for the
installer's pre-install wheel digest verification.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from importlib.metadata import EntryPoint
from typing import Protocol


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DISTRIBUTION_RE = re.compile(r"[-_.]+")


class ProviderProvenanceError(RuntimeError):
    """Provider package provenance could not be authenticated."""


def canonical_distribution_name(value: str) -> str:
    """Return a PEP 503-style canonical distribution name."""
    if not isinstance(value, str) or not value.strip():
        raise ProviderProvenanceError("Provider distribution name is missing")
    return _DISTRIBUTION_RE.sub("-", value).lower()


@dataclass(frozen=True, slots=True)
class ProviderArtifactPolicy:
    """Deployment-owned exact allowlist for one signer Provider package."""

    distribution_name: str
    distribution_version: str
    entry_point_group: str
    entry_point_name: str
    entry_point_value: str

    def __post_init__(self) -> None:
        if not canonical_distribution_name(self.distribution_name):
            raise ProviderProvenanceError("Provider distribution policy is invalid")
        for field_name in (
            "distribution_version",
            "entry_point_group",
            "entry_point_name",
            "entry_point_value",
        ):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ProviderProvenanceError(
                    f"Provider provenance policy field is missing: {field_name}"
                )


@dataclass(frozen=True, slots=True)
class ProviderArtifactAttestation:
    """Installer-produced statement, authenticated by an external trust root."""

    distribution_name: str
    distribution_version: str
    entry_point_group: str
    entry_point_name: str
    entry_point_value: str
    artifact_sha256: str
    source_id: str
    installation_id: str
    policy_revision: int


class ProviderArtifactAttestationVerifier(Protocol):
    """Deployment-owned verifier backed by an independently provisioned root."""

    def verify(
        self,
        attestation: ProviderArtifactAttestation,
        policy: ProviderArtifactPolicy,
    ) -> bool: ...


def verify_provider_entry_point_provenance(
    entry_point: EntryPoint,
    *,
    policy: ProviderArtifactPolicy,
    attestation: ProviderArtifactAttestation,
    verifier: ProviderArtifactAttestationVerifier,
) -> None:
    """Fail closed before EntryPoint.load() unless provenance is authenticated."""
    try:
        if entry_point.group != policy.entry_point_group:
            raise ProviderProvenanceError("Provider Entry Point group is not approved")
        if entry_point.name != policy.entry_point_name:
            raise ProviderProvenanceError("Provider Entry Point name is not approved")
        if entry_point.value != policy.entry_point_value:
            raise ProviderProvenanceError("Provider Entry Point target is not approved")

        distribution = entry_point.dist
        if distribution is None:
            raise ProviderProvenanceError("Provider Entry Point has no owning distribution")
        metadata_name = distribution.metadata.get("Name")
        metadata_version = distribution.version
        if canonical_distribution_name(metadata_name) != canonical_distribution_name(
            policy.distribution_name
        ):
            raise ProviderProvenanceError("Provider distribution name is not approved")
        if metadata_version != policy.distribution_version:
            raise ProviderProvenanceError("Provider distribution version is not approved")

        if (
            canonical_distribution_name(attestation.distribution_name)
            != canonical_distribution_name(policy.distribution_name)
            or attestation.distribution_version != policy.distribution_version
            or attestation.entry_point_group != policy.entry_point_group
            or attestation.entry_point_name != policy.entry_point_name
            or attestation.entry_point_value != policy.entry_point_value
            or not isinstance(attestation.artifact_sha256, str)
            or _SHA256_RE.fullmatch(attestation.artifact_sha256) is None
            or not isinstance(attestation.source_id, str)
            or not attestation.source_id.strip()
            or not isinstance(attestation.installation_id, str)
            or not attestation.installation_id.strip()
            or isinstance(attestation.policy_revision, bool)
            or not isinstance(attestation.policy_revision, int)
            or attestation.policy_revision < 1
        ):
            raise ProviderProvenanceError("Provider artifact attestation fields are invalid")

        if not verifier.verify(attestation, policy):
            raise ProviderProvenanceError("Provider artifact attestation was not authenticated")
    except ProviderProvenanceError:
        raise
    except Exception as exc:
        raise ProviderProvenanceError(
            "Provider artifact provenance verification failed"
        ) from exc
