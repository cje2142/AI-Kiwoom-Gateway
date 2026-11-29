"""Provider artifact provenance contracts for the Writer signer Entry Point.

The runtime validates installed distribution metadata and delegates artifact
attestation authentication to a deployment-owned verifier. Installed package
metadata is not treated as a trust root and is not a substitute for the
installer's pre-install wheel digest verification.
"""
from __future__ import annotations

import base64
import configparser
import hashlib
import binascii
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import EntryPoint
from typing import Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DISTRIBUTION_RE = re.compile(r"[-_.]+")


class ProviderProvenanceError(RuntimeError):
    """Provider package provenance could not be authenticated."""


def sha256_artifact_file(path: str | "Path") -> str:
    """Hash the exact staged artifact bytes in bounded chunks before installation.

    The caller owns staging, trust policy, installation and receipt signing.
    This helper performs no installation, key access, signing or persistence.
    """
    from pathlib import Path

    artifact_path = Path(path)
    if not artifact_path.is_file():
        raise ProviderProvenanceError("staged Provider artifact does not exist")
    digest = hashlib.sha256()
    try:
        with artifact_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ProviderProvenanceError("cannot read staged Provider artifact") from exc
    return digest.hexdigest()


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


# Signed installation receipt contract. Receipt trust is deployment-owned.

_RECEIPT_FIELDS = frozenset({
    "schema_version", "issuer_id", "audience", "issued_at", "not_before",
    "expires_at", "receipt_id", "installation_id", "deployment_id",
    "environment_id", "distribution_name", "distribution_version",
    "wheel_filename", "wheel_sha256", "source_id", "entry_point_group",
    "entry_point_name", "entry_point_value", "lock_digest_algorithm",
    "dependency_lock_sha256", "build_id", "build_commit", "policy_id",
    "policy_revision", "sequence",
})
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


class ProviderInstallationReceiptError(ProviderProvenanceError):
    """The signed deployment installation receipt is invalid or untrusted."""


@dataclass(frozen=True, slots=True)
class ProviderInstallationReceipt:
    """Immutable receipt emitted by a controlled pre-install hashing Installer."""

    payload: dict[str, object]
    signature_algorithm: str
    signing_key_id: str
    signature: str


@dataclass(frozen=True, slots=True)
class ProviderInstallationContext:
    """Runtime-observed deployment identity supplied outside the Provider package."""

    issuer_id: str
    audience: str
    deployment_id: str
    environment_id: str
    installation_id: str
    policy_id: str
    policy_revision: int
    source_id: str
    dependency_lock_sha256: str


class ProviderInstallationReceiptSource(Protocol):
    """Authenticated read-only deployment receipt source."""

    def read_receipt(self, installation_id: str) -> ProviderInstallationReceipt: ...


class ProviderInstallationState(Protocol):
    """Protected monotonic state external to the mutable application package.

    Implementations must make acceptance a single atomic compare-and-set:
    accept only when sequence is strictly greater than the stored sequence.
    """

    def highest_sequence(self, issuer_id: str, deployment_id: str) -> int: ...
    def accept_if_newer(
        self, issuer_id: str, deployment_id: str, sequence: int, receipt_id: str
    ) -> bool: ...


class ProviderInstallationReceiptTrust(Protocol):
    """Out-of-band trust in receipt-signing public keys."""

    def get_public_key(self, key_id: str) -> bytes | None: ...


def _parse_utc(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ProviderInstallationReceiptError(f"receipt {field} is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProviderInstallationReceiptError(f"receipt {field} is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ProviderInstallationReceiptError(f"receipt {field} must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def canonical_installation_receipt_payload(payload: dict[str, object]) -> bytes:
    """Canonical v1 JSON bytes signed by the installer/provenance authority."""
    if not isinstance(payload, dict) or set(payload) != _RECEIPT_FIELDS:
        raise ProviderInstallationReceiptError("receipt payload fields do not match v1 schema")
    if payload.get("schema_version") != 1 or isinstance(payload.get("schema_version"), bool):
        raise ProviderInstallationReceiptError("unsupported receipt schema")
    text_fields = _RECEIPT_FIELDS - {"schema_version", "policy_revision", "sequence"}
    for name in text_fields:
        value = payload.get(name)
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ProviderInstallationReceiptError(f"receipt field is missing or non-canonical: {name}")
    if payload["lock_digest_algorithm"] != "sha256":
        raise ProviderInstallationReceiptError("unsupported dependency lock digest algorithm")
    for name in ("wheel_sha256", "dependency_lock_sha256"):
        value = payload[name]
        if not isinstance(value, str) or _HEX64_RE.fullmatch(value) is None:
            raise ProviderInstallationReceiptError(f"receipt digest is invalid: {name}")
    for name in ("policy_revision", "sequence"):
        value = payload[name]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ProviderInstallationReceiptError(f"receipt counter is invalid: {name}")
    for name in ("issued_at", "not_before", "expires_at"):
        _parse_utc(payload[name], name)
    if not (_parse_utc(payload["issued_at"], "issued_at")
            <= _parse_utc(payload["not_before"], "not_before")
            < _parse_utc(payload["expires_at"], "expires_at")):
        raise ProviderInstallationReceiptError("receipt validity window is invalid")
    try:
        return json.dumps(
            payload, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProviderInstallationReceiptError("receipt payload is not canonical JSON data") from exc


def verify_provider_installation_receipt(
    receipt: ProviderInstallationReceipt,
    *,
    policy: ProviderArtifactPolicy,
    context: ProviderInstallationContext,
    trust: ProviderInstallationReceiptTrust,
    state: ProviderInstallationState,
    now: datetime | None = None,
    max_age_seconds: int = 3600,
    clock_skew_seconds: int = 60,
    commit_state: bool = True,
) -> None:
    """Authenticate and bind a signed pre-install receipt before EntryPoint.load().

    This checks the deployment-issued receipt, not wheel bytes reconstructed
    from installed site-packages. Actual pre-install wheel hashing is an Installer
    responsibility and must be evidenced by this signed receipt.
    """
    try:
        if not isinstance(receipt, ProviderInstallationReceipt):
            raise ProviderInstallationReceiptError("installation receipt is missing")
        payload = receipt.payload
        canonical = canonical_installation_receipt_payload(payload)
        if receipt.signature_algorithm != "Ed25519" or not isinstance(receipt.signing_key_id, str) or not receipt.signing_key_id:
            raise ProviderInstallationReceiptError("receipt signature envelope is invalid")
        try:
            signature = base64.b64decode(receipt.signature, validate=True)
            public_bytes = trust.get_public_key(receipt.signing_key_id)
            if not isinstance(public_bytes, bytes) or len(public_bytes) != 32 or len(signature) != 64:
                raise ProviderInstallationReceiptError("receipt signing trust key is missing or invalid")
            Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical)
        except (binascii.Error, ValueError, InvalidSignature) as exc:
            raise ProviderInstallationReceiptError("receipt signature verification failed") from exc

        expected = {
            "issuer_id": context.issuer_id,
            "audience": context.audience,
            "deployment_id": context.deployment_id,
            "environment_id": context.environment_id,
            "installation_id": context.installation_id,
            "source_id": context.source_id,
            "policy_id": context.policy_id,
            "policy_revision": context.policy_revision,
            "dependency_lock_sha256": context.dependency_lock_sha256,
            "distribution_name": policy.distribution_name,
            "distribution_version": policy.distribution_version,
            "entry_point_group": policy.entry_point_group,
            "entry_point_name": policy.entry_point_name,
            "entry_point_value": policy.entry_point_value,
        }
        for name, value in expected.items():
            actual = payload.get(name)
            if name == "distribution_name":
                if canonical_distribution_name(str(actual)) != canonical_distribution_name(value):
                    raise ProviderInstallationReceiptError(f"receipt binding mismatch: {name}")
            elif actual != value:
                raise ProviderInstallationReceiptError(f"receipt binding mismatch: {name}")

        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise ProviderInstallationReceiptError("verification time must be timezone-aware")
        current = current.astimezone(timezone.utc)
        issued = _parse_utc(payload["issued_at"], "issued_at")
        not_before = _parse_utc(payload["not_before"], "not_before")
        expires = _parse_utc(payload["expires_at"], "expires_at")
        age = (current - issued).total_seconds()
        if age < -clock_skew_seconds or age > max_age_seconds or current < not_before or current >= expires:
            raise ProviderInstallationReceiptError("receipt is stale or outside its validity window")

        sequence = int(payload["sequence"])
        highest = state.highest_sequence(context.issuer_id, context.deployment_id)
        if sequence <= highest:
            raise ProviderInstallationReceiptError(
                "receipt sequence is replayed or rolled back"
            )
        if commit_state and not state.accept_if_newer(
            context.issuer_id, context.deployment_id, sequence, str(payload["receipt_id"])
        ):
            raise ProviderInstallationReceiptError(
                "receipt sequence is replayed or rolled back"
            )
    except ProviderInstallationReceiptError:
        raise
    except Exception as exc:
        raise ProviderInstallationReceiptError("installation receipt verification failed") from exc


def verify_provider_installation_provenance(
    entry_point: EntryPoint,
    *,
    policy: ProviderArtifactPolicy,
    receipt: ProviderInstallationReceipt,
    context: ProviderInstallationContext,
    trust: ProviderInstallationReceiptTrust,
    state: ProviderInstallationState,
    now: datetime | None = None,
    commit_state: bool = True,
) -> None:
    """Bind receipt to the selected installed Entry Point before code loading."""
    distribution = getattr(entry_point, "dist", None)
    if distribution is None:
        raise ProviderInstallationReceiptError("Provider Entry Point has no owning distribution")
    if (
        getattr(entry_point, "group", None) != policy.entry_point_group
        or getattr(entry_point, "name", None) != policy.entry_point_name
        or getattr(entry_point, "value", None) != policy.entry_point_value
        or canonical_distribution_name(distribution.metadata.get("Name"))
            != canonical_distribution_name(policy.distribution_name)
        or distribution.version != policy.distribution_version
    ):
        raise ProviderInstallationReceiptError("installed Provider metadata does not match policy")
    verify_provider_installation_receipt(
        receipt, policy=policy, context=context, trust=trust, state=state,
        now=now, commit_state=commit_state,
    )


# Controlled Installer hand-off. Receipt authority and deployment state are
# deliberately supplied by the deployment owner, never constructed here.
from email.parser import Parser
from pathlib import Path
from zipfile import BadZipFile, ZipFile


@dataclass(frozen=True, slots=True)
class ProviderInstallationRequest:
    """Deployment-owned Receipt fields supplied after release/policy verification."""

    issuer_id: str
    audience: str
    issued_at: str
    not_before: str
    expires_at: str
    receipt_id: str
    installation_id: str
    deployment_id: str
    environment_id: str
    source_id: str
    dependency_lock_sha256: str
    build_id: str
    build_commit: str
    policy_id: str
    policy_revision: int
    sequence: int


class ProviderInstallationReceiptIssuer(Protocol):
    """Protected deployment authority: signs and publishes a canonical receipt."""

    def issue(self, payload: dict[str, object]) -> ProviderInstallationReceipt: ...


@dataclass(frozen=True, slots=True)
class PreparedProviderInstallation:
    """Verified original Wheel digest and the signed Receipt returned by authority."""

    wheel_path: Path
    wheel_filename: str
    wheel_sha256: str
    distribution_name: str
    distribution_version: str
    receipt: ProviderInstallationReceipt


def _inspect_provider_wheel(
    wheel_path: Path, *, policy: ProviderArtifactPolicy
) -> tuple[str, str]:
    """Check Wheel filename and embedded metadata against the exact policy."""
    filename = wheel_path.name
    if not filename.endswith(".whl"):
        raise ProviderProvenanceError("Provider artifact must be a .whl file")
    try:
        from packaging.utils import parse_wheel_filename

        filename_name, filename_version, _build, _tags = parse_wheel_filename(filename)
        if canonical_distribution_name(str(filename_name)) != canonical_distribution_name(
            policy.distribution_name
        ) or str(filename_version) != policy.distribution_version:
            raise ProviderProvenanceError("Wheel filename does not match Provider policy")
        with ZipFile(wheel_path) as archive:
            metadata_names = [
                name for name in archive.namelist()
                if name.endswith(".dist-info/METADATA") and name.count("/") == 1
            ]
            wheel_metadata_names = [
                name for name in archive.namelist()
                if name.endswith(".dist-info/WHEEL") and name.count("/") == 1
            ]
            entry_points_names = [
                name for name in archive.namelist()
                if name.endswith(".dist-info/entry_points.txt") and name.count("/") == 1
            ]
            if (
                len(metadata_names) != 1
                or len(wheel_metadata_names) != 1
                or len(entry_points_names) != 1
            ):
                raise ProviderProvenanceError(
                    "Wheel must contain exactly one METADATA, WHEEL and entry_points.txt file"
                )
            dist_info_roots = {
                name.split("/", 1)[0]
                for name in metadata_names + wheel_metadata_names + entry_points_names
            }
            if len(dist_info_roots) != 1:
                raise ProviderProvenanceError(
                    "Wheel metadata files must belong to the same dist-info directory"
                )
            metadata = Parser().parsestr(archive.read(metadata_names[0]).decode("utf-8"))
            if (
                canonical_distribution_name(metadata.get("Name", ""))
                != canonical_distribution_name(policy.distribution_name)
                or metadata.get("Version") != policy.distribution_version
            ):
                raise ProviderProvenanceError("Wheel embedded metadata does not match Provider policy")
            wheel_metadata = Parser().parsestr(
                archive.read(wheel_metadata_names[0]).decode("utf-8")
            )
            if wheel_metadata.get("Wheel-Version") is None:
                raise ProviderProvenanceError("Wheel metadata is incomplete")

            entry_points = configparser.ConfigParser(interpolation=None, strict=True)
            entry_points.optionxform = str
            entry_points.read_string(
                archive.read(entry_points_names[0]).decode("utf-8")
            )
            if (
                not entry_points.has_section(policy.entry_point_group)
                or not entry_points.has_option(
                    policy.entry_point_group, policy.entry_point_name
                )
                or entry_points.get(
                    policy.entry_point_group, policy.entry_point_name, raw=True
                ).strip() != policy.entry_point_value
            ):
                raise ProviderProvenanceError(
                    "Wheel Entry Point declaration does not match Provider policy"
                )
    except ProviderProvenanceError:
        raise
    except (OSError, BadZipFile, UnicodeError, KeyError, ValueError, configparser.Error) as exc:
        raise ProviderProvenanceError("Provider Wheel could not be inspected") from exc
    return policy.distribution_name, policy.distribution_version


def prepare_provider_installation(
    wheel_path: str | Path,
    *,
    policy: ProviderArtifactPolicy,
    context: ProviderInstallationContext,
    request: ProviderInstallationRequest,
    issuer: ProviderInstallationReceiptIssuer,
) -> PreparedProviderInstallation:
    """Hash a real staged Wheel, bind it to v1 Receipt fields, and hand off to issuer.

    The caller must stage the exact approved Wheel and independently verify its
    release signature, approved source, signed policy and dependency lock first.
    This function does not download or install packages and owns no keys, trust
    roots or storage. The injected issuer must sign with an externally protected
    key and publish through deployment-owned storage.
    """
    if issuer is None or not callable(getattr(issuer, "issue", None)):
        raise ProviderInstallationReceiptError("deployment Receipt issuer is required")
    artifact = Path(wheel_path)
    if not artifact.is_file():
        raise ProviderInstallationReceiptError("staged Provider Wheel does not exist")

    distribution_name, distribution_version = _inspect_provider_wheel(
        artifact, policy=policy
    )
    wheel_sha256 = sha256_artifact_file(artifact)
    bindings = {
        "issuer_id": (request.issuer_id, context.issuer_id),
        "audience": (request.audience, context.audience),
        "installation_id": (request.installation_id, context.installation_id),
        "deployment_id": (request.deployment_id, context.deployment_id),
        "environment_id": (request.environment_id, context.environment_id),
        "source_id": (request.source_id, context.source_id),
        "policy_id": (request.policy_id, context.policy_id),
        "policy_revision": (request.policy_revision, context.policy_revision),
        "dependency_lock_sha256": (
            request.dependency_lock_sha256, context.dependency_lock_sha256
        ),
    }
    for field, (provided, expected) in bindings.items():
        if provided != expected:
            raise ProviderInstallationReceiptError(
                f"Installer request does not match deployment context: {field}"
            )

    payload: dict[str, object] = {
        "schema_version": 1,
        "issuer_id": request.issuer_id,
        "audience": request.audience,
        "issued_at": request.issued_at,
        "not_before": request.not_before,
        "expires_at": request.expires_at,
        "receipt_id": request.receipt_id,
        "installation_id": request.installation_id,
        "deployment_id": request.deployment_id,
        "environment_id": request.environment_id,
        "distribution_name": distribution_name,
        "distribution_version": distribution_version,
        "wheel_filename": artifact.name,
        "wheel_sha256": wheel_sha256,
        "source_id": request.source_id,
        "entry_point_group": policy.entry_point_group,
        "entry_point_name": policy.entry_point_name,
        "entry_point_value": policy.entry_point_value,
        "lock_digest_algorithm": "sha256",
        "dependency_lock_sha256": request.dependency_lock_sha256,
        "build_id": request.build_id,
        "build_commit": request.build_commit,
        "policy_id": request.policy_id,
        "policy_revision": request.policy_revision,
        "sequence": request.sequence,
    }
    canonical_installation_receipt_payload(payload)
    receipt = issuer.issue(payload)
    if not isinstance(receipt, ProviderInstallationReceipt):
        raise ProviderInstallationReceiptError("deployment issuer returned an invalid Receipt")
    if receipt.payload != payload:
        raise ProviderInstallationReceiptError("issued Receipt payload differs from staged Wheel")
    if (
        receipt.signature_algorithm != "Ed25519"
        or not isinstance(receipt.signing_key_id, str)
        or not receipt.signing_key_id.strip()
        or not isinstance(receipt.signature, str)
        or not receipt.signature.strip()
    ):
        raise ProviderInstallationReceiptError("deployment issuer returned an invalid signature envelope")
    return PreparedProviderInstallation(
        wheel_path=artifact,
        wheel_filename=artifact.name,
        wheel_sha256=wheel_sha256,
        distribution_name=distribution_name,
        distribution_version=distribution_version,
        receipt=receipt,
    )
