"""Receipt v2 verification primitives for the N2-E Writer pre-load boundary.

Trust Bundle and RAS authentication are injected as already-verified deployment
contracts. This module never discovers trust roots, accesses credentials, or
persists sequence state. It does not by itself close Windows ACL/TOCTOU risks.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol
from types import MappingProxyType

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ai_kiwoom_gateway.capture.provider_inventory import (
    InstalledInventoryError,
    installed_inventory_sha256,
    verify_installed_inventory,
)


_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_B64URL = re.compile(r"^[A-Za-z0-9_-]{86}==$|^[A-Za-z0-9_-]{86}$")
_TOP = {
    "schema", "receipt_id", "issuer_id", "issued_at", "approval", "artifact",
    "installation", "inventory", "policy", "source", "build", "target",
    "transaction", "validity",
}
_CHILD_FIELDS = {
    "approval": {"approval_id", "ras_sha256", "release_sequence", "trust_bundle_sequence"},
    "artifact": {"package_name", "package_version", "wheel_sha256", "wheel_size", "dependency_lock_sha256"},
    "installation": {"installation_id", "target_id", "target_context_sha256", "install_sequence", "toolchain_sha256"},
    "inventory": {"schema", "sha256", "file_count", "total_bytes", "entry_point", "generated_at", "manifest_ref", "normalization_version"},
    "policy": {"policy_id", "revision", "sha256"},
    "source": {"source_id", "revision"},
    "build": {"build_id", "commit", "provenance_sha256"},
    "target": {"python_implementation", "python_version", "abi", "platform", "install_root_id"},
    "transaction": {"transaction_id", "installer_build_id", "toolchain_sha256", "started_at", "completed_at"},
    "validity": {"not_before", "expires_at"},
    "inventory.entry_point": {"group", "name", "value"},
}
_REQUIRED = {
    "approval": {"approval_id", "ras_sha256", "release_sequence", "trust_bundle_sequence"},
    "artifact": {"package_name", "package_version", "wheel_sha256", "wheel_size", "dependency_lock_sha256"},
    "installation": {"installation_id", "target_id", "target_context_sha256", "install_sequence", "toolchain_sha256"},
    "inventory": {"schema", "sha256", "file_count", "total_bytes", "entry_point", "generated_at"},
    "policy": {"policy_id", "revision", "sha256"},
    "source": {"source_id", "revision"},
    "build": {"build_id", "commit", "provenance_sha256"},
    "target": {"python_implementation", "python_version", "abi", "platform", "install_root_id"},
    "transaction": {"transaction_id", "installer_build_id", "toolchain_sha256", "started_at", "completed_at"},
    "validity": {"not_before", "expires_at"},
    "inventory.entry_point": {"group", "name", "value"},
}


class ProviderInstallationReceiptV2Error(ValueError):
    """Receipt v2 is malformed, untrusted, stale, replayed, or mismatched."""


class ReceiptV2Trust(Protocol):
    """Public key lookup backed by an independently verified Trust Bundle."""

    def get_public_key(self, key_id: str, purpose: str) -> bytes | None: ...


class ReceiptV2TrustBundleVerifier(Protocol):
    """Authenticate the current root-signed Trust Bundle."""

    def verify_current_bundle(
        self, *, expected_root_id: str, expected_sequence: int
    ) -> "VerifiedTrustBundle": ...


class ReceiptV2ReleaseApprovalVerifier(Protocol):
    """Authenticate an immutable RAS using one accepted Trust Bundle."""

    def verify_release_approval(
        self, *, ras_sha256: str, approval_id: str, trust_snapshot: "VerifiedTrustBundle"
    ) -> VerifiedReleaseApproval: ...


@dataclass(frozen=True, slots=True)
class VerifiedTrustKey:
    key_id: str
    purpose: str
    algorithm: str
    public_key: bytes
    status: str
    not_before: datetime
    not_after: datetime
    issuer_id: str
    allowed_operations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VerifiedTrustBundle:
    root_id: str
    sequence: int
    canonical_sha256: str
    previous_bundle_sha256: str | None
    keys: Mapping[str, VerifiedTrustKey]
    policies: Mapping[tuple[str, int], tuple[str, str]]

    @property
    def authenticated(self) -> bool:
        return True

    def get_public_key(self, key_id: str, purpose: str) -> bytes | None:
        record = self.keys.get(key_id)
        if record is None or record.purpose != purpose or record.algorithm != "Ed25519":
            return None
        now = datetime.now(timezone.utc)
        if record.status != "ACTIVE" or now < record.not_before or now >= record.not_after:
            return None
        if len(record.public_key) != 32:
            return None
        required_operation = {
            "RELEASE_APPROVAL": "SIGN_RELEASE_APPROVAL",
            "INSTALLATION_RECEIPT": "SIGN_INSTALLATION_RECEIPT",
            "WRITER_MANIFEST": "SIGN_WRITER_MANIFEST",
            "TRUST_ROOT": "ROTATE_TRUST",
        }.get(purpose)
        if required_operation not in record.allowed_operations and "VERIFY_ONLY" not in record.allowed_operations:
            return None
        return record.public_key

    def has_active_policy(self, policy_id: str, revision: int, sha256: str) -> bool:
        return self.policies.get((policy_id, revision)) == (sha256, "ACTIVE")


class ReceiptV2TrustBundleSource(Protocol):
    def read_trust_bundle(self, root_id: str, sequence: int) -> bytes: ...


class ReceiptV2TrustBundleState(Protocol):
    def get_trust_bundle_checkpoint(self, root_id: str) -> tuple[int, str | None]: ...


class ReceiptV2ReleaseApprovalSource(Protocol):
    def read_release_approval(self, ras_sha256: str) -> bytes: ...


class SignedTrustBundleVerifier:
    """Verify root-signed bundles against an independently pinned root key."""

    _PAYLOAD_FIELDS = {
        "schema", "bundle_id", "root_id", "sequence", "issued_at", "not_before",
        "expires_at", "previous_bundle_sha256", "keys", "policies",
    }
    _KEY_REQUIRED = {
        "key_id", "purpose", "algorithm", "public_key", "public_key_sha256",
        "status", "not_before", "not_after", "issuer_id", "allowed_operations",
    }
    _KEY_OPTIONAL = {
        "predecessor_key_id", "successor_key_id", "revoked_at",
        "revocation_effective_at", "reason_ref",
    }
    _PURPOSES = {
        "RELEASE_APPROVAL", "INSTALLATION_RECEIPT", "WRITER_MANIFEST", "TRUST_ROOT",
    }
    _OPERATIONS = {
        "SIGN_RELEASE_APPROVAL", "SIGN_INSTALLATION_RECEIPT",
        "SIGN_WRITER_MANIFEST", "VERIFY_ONLY", "ROTATE_TRUST",
    }

    def __init__(
        self, *, source: ReceiptV2TrustBundleSource, state: ReceiptV2TrustBundleState,
        root_id: str, root_key_id: str, root_public_key: bytes,
        root_public_key_sha256: str, public_key_decoder: Callable[[str], bytes],
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(root_id, str) or not root_id.strip():
            raise ValueError("pinned Trust Bundle root ID is required")
        if not isinstance(root_key_id, str) or not root_key_id.strip():
            raise ValueError("pinned Trust Bundle root key ID is required")
        if not isinstance(root_public_key, bytes) or len(root_public_key) != 32:
            raise ValueError("pinned Trust Bundle Ed25519 root key must be 32 bytes")
        if not _SHA256.fullmatch(root_public_key_sha256 or ""):
            raise ValueError("pinned Trust Bundle root fingerprint is invalid")
        if hashlib.sha256(root_public_key).hexdigest() != root_public_key_sha256:
            raise ValueError("pinned Trust Bundle root fingerprint mismatch")
        if not callable(public_key_decoder):
            raise ValueError("Trust Bundle public-key decoder is required")
        self._source, self._state = source, state
        self._root_id, self._root_key_id = root_id, root_key_id
        self._root_public_key = root_public_key
        self._decoder = public_key_decoder
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def verify_current_bundle(
        self, *, expected_root_id: str, expected_sequence: int
    ) -> VerifiedTrustBundle:
        try:
            if expected_root_id != self._root_id:
                raise ProviderInstallationReceiptV2Error("Trust Bundle root ID is not pinned")
            if isinstance(expected_sequence, bool) or not isinstance(expected_sequence, int) or expected_sequence < 1:
                raise ProviderInstallationReceiptV2Error("Trust Bundle sequence claim is invalid")
            raw = self._source.read_trust_bundle(expected_root_id, expected_sequence)
            document = json.loads(
                raw.decode("utf-8", errors="strict"),
                object_pairs_hook=_unique_pairs,
                parse_float=_reject_float,
                parse_constant=_reject_constant,
            )
            if not isinstance(document, dict) or set(document) != self._PAYLOAD_FIELDS | {"envelope"}:
                raise ProviderInstallationReceiptV2Error("Trust Bundle fields are invalid")
            envelope = document["envelope"]
            if (
                not isinstance(envelope, dict)
                or set(envelope) != {"algorithm", "root_key_id", "value"}
                or envelope.get("algorithm") != "Ed25519"
                or envelope.get("root_key_id") != self._root_key_id
                or not isinstance(envelope.get("value"), str)
                or not _B64URL.fullmatch(envelope["value"])
            ):
                raise ProviderInstallationReceiptV2Error("Trust Bundle root signature envelope is invalid")
            payload = {key: value for key, value in document.items() if key != "envelope"}
            canonical = json.dumps(
                payload, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")
            signature = base64.urlsafe_b64decode(
                envelope["value"] + "=" * ((4 - len(envelope["value"]) % 4) % 4)
            )
            if len(signature) != 64:
                raise ProviderInstallationReceiptV2Error("Trust Bundle root signature length is invalid")
            Ed25519PublicKey.from_public_bytes(self._root_public_key).verify(signature, canonical)
            bundle_id = payload.get("bundle_id")
            if not isinstance(bundle_id, str) or not bundle_id.strip():
                raise ProviderInstallationReceiptV2Error("Trust Bundle ID is invalid")
            if (
                payload.get("schema") != "n2e.trust-bundle.v1"
                or payload.get("root_id") != self._root_id
                or isinstance(payload.get("sequence"), bool)
                or payload.get("sequence") != expected_sequence
            ):
                raise ProviderInstallationReceiptV2Error("Trust Bundle schema, root, or sequence mismatch")

            issued = _parse_time(payload["issued_at"], "Trust Bundle issued_at")
            not_before = _parse_time(payload["not_before"], "Trust Bundle not_before")
            expires = _parse_time(payload["expires_at"], "Trust Bundle expires_at")
            now = self._clock()
            if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
                raise ProviderInstallationReceiptV2Error("Trust Bundle verifier clock is invalid")
            now = now.astimezone(timezone.utc)
            if not (issued <= not_before < expires) or now < not_before or now >= expires:
                raise ProviderInstallationReceiptV2Error("Trust Bundle is stale or outside validity")
            previous = payload["previous_bundle_sha256"]
            if previous is not None and (
                not isinstance(previous, str) or not _SHA256.fullmatch(previous)
            ):
                raise ProviderInstallationReceiptV2Error("Trust Bundle previous digest is invalid")

            current_sequence, current_digest = self._state.get_trust_bundle_checkpoint(self._root_id)
            digest = hashlib.sha256(canonical).hexdigest()
            if current_sequence == 0:
                if expected_sequence != 1 or previous is not None:
                    raise ProviderInstallationReceiptV2Error("Trust Bundle initial checkpoint is invalid")
            elif expected_sequence == current_sequence:
                if digest != current_digest:
                    raise ProviderInstallationReceiptV2Error("Trust Bundle sequence equivocation detected")
            elif expected_sequence == current_sequence + 1:
                if previous != current_digest:
                    raise ProviderInstallationReceiptV2Error("Trust Bundle chain digest mismatch")
            else:
                raise ProviderInstallationReceiptV2Error("Trust Bundle rollback or sequence gap detected")

            keys: dict[str, VerifiedTrustKey] = {}
            fingerprints: set[str] = set()
            if not isinstance(payload["keys"], list) or not payload["keys"]:
                raise ProviderInstallationReceiptV2Error("Trust Bundle keys are missing")
            for item in payload["keys"]:
                if (
                    not isinstance(item, dict)
                    or not self._KEY_REQUIRED.issubset(item)
                    or set(item) - self._KEY_REQUIRED - self._KEY_OPTIONAL
                ):
                    raise ProviderInstallationReceiptV2Error("Trust Bundle key record fields are invalid")
                key_id, purpose, status = item["key_id"], item["purpose"], item["status"]
                if (
                    not isinstance(key_id, str) or not key_id.strip() or key_id in keys
                    or purpose not in self._PURPOSES
                    or item["algorithm"] != "Ed25519"
                    or status not in {"PENDING_PROVISION", "ACTIVE", "SUSPENDED", "REVOKED", "RETIRED"}
                    or not isinstance(item["issuer_id"], str) or not item["issuer_id"].strip()
                ):
                    raise ProviderInstallationReceiptV2Error("Trust Bundle key identity or status is invalid")
                if not isinstance(item["public_key"], str) or not item["public_key"].strip():
                    raise ProviderInstallationReceiptV2Error("Trust Bundle public key encoding is missing")
                public_key = self._decoder(item["public_key"])
                fingerprint = item["public_key_sha256"]
                if (
                    not isinstance(public_key, bytes) or len(public_key) != 32
                    or not isinstance(fingerprint, str)
                    or hashlib.sha256(public_key).hexdigest() != fingerprint
                    or fingerprint in fingerprints
                ):
                    raise ProviderInstallationReceiptV2Error("Trust Bundle public key fingerprint mismatch")
                key_before = _parse_time(item["not_before"], "Trust Bundle key not_before")
                key_after = _parse_time(item["not_after"], "Trust Bundle key not_after")
                if key_before >= key_after or key_before < not_before or key_after > expires:
                    raise ProviderInstallationReceiptV2Error("Trust Bundle key validity is invalid")
                operations = item["allowed_operations"]
                purpose_operations = {
                    "RELEASE_APPROVAL": {"SIGN_RELEASE_APPROVAL", "VERIFY_ONLY"},
                    "INSTALLATION_RECEIPT": {"SIGN_INSTALLATION_RECEIPT", "VERIFY_ONLY"},
                    "WRITER_MANIFEST": {"SIGN_WRITER_MANIFEST", "VERIFY_ONLY"},
                    "TRUST_ROOT": {"ROTATE_TRUST", "VERIFY_ONLY"},
                }
                if (
                    not isinstance(operations, list) or not operations
                    or len(operations) != len(set(operations))
                    or any(operation not in self._OPERATIONS for operation in operations)
                    or any(operation not in purpose_operations[purpose] for operation in operations)
                ):
                    raise ProviderInstallationReceiptV2Error("Trust Bundle allowed operations violate key purpose")
                keys[key_id] = VerifiedTrustKey(
                    key_id=key_id, purpose=purpose, algorithm="Ed25519",
                    public_key=public_key, status=status,
                    not_before=key_before, not_after=key_after,
                    issuer_id=item["issuer_id"], allowed_operations=tuple(operations),
                )
                fingerprints.add(fingerprint)

            policies: dict[tuple[str, int], tuple[str, str]] = {}
            if not isinstance(payload["policies"], list) or not payload["policies"]:
                raise ProviderInstallationReceiptV2Error("Trust Bundle policies are missing")
            for item in payload["policies"]:
                if not isinstance(item, dict) or set(item) != {"policy_id", "revision", "sha256", "status"}:
                    raise ProviderInstallationReceiptV2Error("Trust Bundle policy record fields are invalid")
                policy_id, revision, sha256_value, status = (
                    item["policy_id"], item["revision"], item["sha256"], item["status"]
                )
                if (
                    not isinstance(policy_id, str) or not policy_id.strip()
                    or isinstance(revision, bool) or not isinstance(revision, int) or revision < 1
                    or not isinstance(sha256_value, str) or not _SHA256.fullmatch(sha256_value)
                    or status not in {"ACTIVE", "SUSPENDED", "REVOKED", "RETIRED"}
                    or (policy_id, revision) in policies
                ):
                    raise ProviderInstallationReceiptV2Error("Trust Bundle policy record is invalid")
                policies[(policy_id, revision)] = (sha256_value, status)

            return VerifiedTrustBundle(
                root_id=self._root_id, sequence=expected_sequence,
                canonical_sha256=digest, previous_bundle_sha256=previous,
                keys=MappingProxyType(keys), policies=MappingProxyType(policies),
            )
        except ProviderInstallationReceiptV2Error:
            raise
        except Exception as exc:
            raise ProviderInstallationReceiptV2Error("Trust Bundle verification failed closed") from exc


class SignedReleaseApprovalVerifier:
    """Verify a content-addressed RAS using one authenticated Trust Bundle."""

    _TOP = {
        "schema", "approval_id", "issuer_id", "issued_at", "not_before", "expires_at",
        "release_sequence", "package", "artifact", "source", "build", "dependency_lock",
        "policy", "entry_point", "target", "channel",
    }

    def __init__(
        self, *, source: ReceiptV2ReleaseApprovalSource,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._source = source
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def verify_release_approval(
        self, *, ras_sha256: str, approval_id: str, trust_snapshot: VerifiedTrustBundle
    ) -> "VerifiedReleaseApproval":
        try:
            if not _SHA256.fullmatch(ras_sha256 or ""):
                raise ProviderInstallationReceiptV2Error("RAS digest is invalid")
            raw = self._source.read_release_approval(ras_sha256)
            document = json.loads(
                raw.decode("utf-8", errors="strict"),
                object_pairs_hook=_unique_pairs,
                parse_float=_reject_float,
                parse_constant=_reject_constant,
            )
            if not isinstance(document, dict) or set(document) != {"payload", "envelope"}:
                raise ProviderInstallationReceiptV2Error("RAS wire document fields are invalid")
            payload, envelope = document["payload"], document["envelope"]
            if not isinstance(payload, dict) or set(payload) != self._TOP:
                raise ProviderInstallationReceiptV2Error("RAS payload fields are invalid")
            if (
                not isinstance(envelope, dict)
                or set(envelope) != {"algorithm", "key_id", "value"}
                or envelope.get("algorithm") != "Ed25519"
                or not isinstance(envelope.get("key_id"), str)
                or not isinstance(envelope.get("value"), str)
                or not _B64URL.fullmatch(envelope["value"])
            ):
                raise ProviderInstallationReceiptV2Error("RAS signature envelope is invalid")
            canonical = json.dumps(
                payload, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False,
            ).encode("utf-8")
            digest = hashlib.sha256(canonical).hexdigest()
            if digest != ras_sha256 or payload.get("approval_id") != approval_id:
                raise ProviderInstallationReceiptV2Error("RAS digest or approval ID mismatch")
            ras_key_record = trust_snapshot.keys.get(envelope["key_id"])
            if (
                ras_key_record is None
                or ras_key_record.issuer_id != payload.get("issuer_id")
                or ras_key_record.purpose != "RELEASE_APPROVAL"
            ):
                raise ProviderInstallationReceiptV2Error("RAS signing key issuer or purpose mismatch")
            public_key = trust_snapshot.get_public_key(envelope["key_id"], "RELEASE_APPROVAL")
            signature = base64.urlsafe_b64decode(
                envelope["value"] + "=" * ((4 - len(envelope["value"]) % 4) % 4)
            )
            if not isinstance(public_key, bytes) or len(public_key) != 32 or len(signature) != 64:
                raise ProviderInstallationReceiptV2Error("RAS signing key or signature is invalid")
            Ed25519PublicKey.from_public_bytes(public_key).verify(signature, canonical)

            def text(value: Any, field: str) -> str:
                if not isinstance(value, str) or not value.strip() or value != value.strip():
                    raise ProviderInstallationReceiptV2Error(f"RAS {field} is invalid")
                return value

            def obj(value: Any, fields: set[str], field: str) -> Mapping[str, Any]:
                if not isinstance(value, dict) or set(value) != fields:
                    raise ProviderInstallationReceiptV2Error(f"RAS {field} fields are invalid")
                return value

            if payload["schema"] != "n2e.release-approval.v1":
                raise ProviderInstallationReceiptV2Error("unsupported RAS schema")
            for field in ("approval_id", "issuer_id", "channel"):
                text(payload[field], field)
            sequence = payload["release_sequence"]
            if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
                raise ProviderInstallationReceiptV2Error("RAS release sequence is invalid")
            issued = _parse_time(payload["issued_at"], "RAS issued_at")
            not_before = _parse_time(payload["not_before"], "RAS not_before")
            expires = _parse_time(payload["expires_at"], "RAS expires_at")
            now = self._clock()
            if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
                raise ProviderInstallationReceiptV2Error("RAS verifier clock is invalid")
            now = now.astimezone(timezone.utc)
            if not (issued <= not_before < expires) or now < not_before or now >= expires:
                raise ProviderInstallationReceiptV2Error("RAS is stale or outside validity")

            package = obj(payload["package"], {"name", "version"}, "package")
            artifact = obj(payload["artifact"], {"filename", "sha256", "size"}, "artifact")
            source = obj(payload["source"], {"source_id", "revision"}, "source")
            build = obj(payload["build"], {"build_id", "commit", "provenance_sha256"}, "build")
            lock = obj(payload["dependency_lock"], {"sha256"}, "dependency_lock")
            policy = obj(payload["policy"], {"policy_id", "revision", "sha256"}, "policy")
            entry = obj(payload["entry_point"], {"group", "name", "value"}, "entry_point")
            target = obj(payload["target"], {"python_implementation", "python_version", "abi", "platform"}, "target")
            package_name = text(package["name"], "package.name")
            package_version = text(package["version"], "package.version")
            wheel_filename = text(artifact["filename"], "artifact.filename")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,254}\.whl", wheel_filename):
                raise ProviderInstallationReceiptV2Error("RAS Wheel filename is invalid")
            wheel_sha = text(artifact["sha256"], "artifact.sha256")
            if not _SHA256.fullmatch(wheel_sha):
                raise ProviderInstallationReceiptV2Error("RAS Wheel digest is invalid")
            wheel_size = artifact["size"]
            if isinstance(wheel_size, bool) or not isinstance(wheel_size, int) or wheel_size < 1:
                raise ProviderInstallationReceiptV2Error("RAS Wheel size is invalid")
            source_id = text(source["source_id"], "source.source_id")
            source_revision = text(source["revision"], "source.revision")
            build_id = text(build["build_id"], "build.build_id")
            build_commit = text(build["commit"], "build.commit")
            provenance_sha = text(build["provenance_sha256"], "build.provenance_sha256")
            dependency_lock_sha = text(lock["sha256"], "dependency_lock.sha256")
            policy_id = text(policy["policy_id"], "policy.policy_id")
            policy_revision = policy["revision"]
            policy_sha = text(policy["sha256"], "policy.sha256")
            if (
                not _SHA256.fullmatch(provenance_sha)
                or not _SHA256.fullmatch(dependency_lock_sha)
                or not _SHA256.fullmatch(policy_sha)
                or not re.fullmatch(r"[0-9a-f]{40,64}", source_revision)
                or not re.fullmatch(r"[0-9a-f]{40,64}", build_commit)
                or build_commit != source_revision
                or isinstance(policy_revision, bool)
                or not isinstance(policy_revision, int)
                or policy_revision < 1
            ):
                raise ProviderInstallationReceiptV2Error("RAS build, source, lock, or policy digest is invalid")
            if not trust_snapshot.has_active_policy(policy_id, policy_revision, policy_sha):
                raise ProviderInstallationReceiptV2Error("RAS policy is not active in the verified Trust Bundle")
            entry_group = text(entry["group"], "entry_point.group")
            entry_name = text(entry["name"], "entry_point.name")
            entry_value = text(entry["value"], "entry_point.value")
            target_values = {key: text(value, f"target.{key}") for key, value in target.items()}
            return VerifiedReleaseApproval(
                canonical_sha256=digest,
                approval_id=approval_id,
                issuer_id=text(payload["issuer_id"], "issuer_id"),
                release_sequence=sequence,
                trust_bundle_sequence=trust_snapshot.sequence,
                package_name=package_name,
                package_version=package_version,
                wheel_sha256=wheel_sha,
                wheel_size=wheel_size,
                dependency_lock_sha256=dependency_lock_sha,
                source_id=source_id,
                source_revision=source_revision,
                build_id=build_id,
                build_commit=build_commit,
                provenance_sha256=provenance_sha,
                policy_id=policy_id,
                policy_revision=policy_revision,
                policy_sha256=policy_sha,
                entry_point_group=entry_group,
                entry_point_name=entry_name,
                entry_point_value=entry_value,
                channel=text(payload["channel"], "channel"),
                target=MappingProxyType(target_values),
            )
        except ProviderInstallationReceiptV2Error:
            raise
        except Exception as exc:
            raise ProviderInstallationReceiptV2Error("RAS verification failed closed") from exc




class ReceiptV2InventorySource(Protocol):
    """Read-only immutable inventory retrieval bound to its signed reference and digest."""

    def read_inventory(self, manifest_ref: str, expected_sha256: str) -> bytes: ...


class ReceiptV2SequenceState(Protocol):
    """One durable atomic CAS across independent trust, release, install and receipt scopes."""

    def get_trust_bundle_checkpoint(self, root_id: str) -> tuple[int, str | None]: ...

    def accept_verified(
        self, *, root_id: str, trust_bundle_sequence: int, trust_bundle_sha256: str,
        release_scope: str, release_sequence: int, release_approval_sha256: str,
        install_scope: str, install_sequence: int, receipt_id: str, receipt_sha256: str,
    ) -> bool: ...


@dataclass(frozen=True, slots=True)
class VerifiedReleaseApproval:
    """RAS claims returned only by a separate successful RAS signature verifier."""

    canonical_sha256: str
    approval_id: str
    issuer_id: str
    release_sequence: int
    trust_bundle_sequence: int
    package_name: str
    package_version: str
    wheel_sha256: str
    wheel_size: int
    dependency_lock_sha256: str
    source_id: str
    source_revision: str
    build_id: str
    build_commit: str
    provenance_sha256: str
    policy_id: str
    policy_revision: int
    policy_sha256: str
    entry_point_group: str
    entry_point_name: str
    entry_point_value: str
    channel: str
    target: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class ReceiptV2Envelope:
    algorithm: str
    key_id: str
    value: str


@dataclass(frozen=True, slots=True)
class ProviderInstallationReceiptV2:
    payload: Mapping[str, Any]
    envelope: ReceiptV2Envelope
    raw_sha256: str


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProviderInstallationReceiptV2Error("duplicate JSON object key")
        result[key] = value
    return result


def _reject_float(value: str) -> None:
    raise ProviderInstallationReceiptV2Error("floating-point JSON values are forbidden")


def _reject_constant(value: str) -> None:
    raise ProviderInstallationReceiptV2Error(f"non-standard JSON number is forbidden: {value}")


def load_receipt_v2(raw: str | bytes) -> ProviderInstallationReceiptV2:
    if isinstance(raw, bytes):
        raw_bytes = raw
        try:
            text = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ProviderInstallationReceiptV2Error("Receipt must be UTF-8") from exc
    elif isinstance(raw, str):
        text = raw
        raw_bytes = raw.encode("utf-8", errors="strict")
    else:
        raise ProviderInstallationReceiptV2Error("Receipt must be UTF-8 text or bytes")
    try:
        document = json.loads(
            text, object_pairs_hook=_unique_pairs,
            parse_float=_reject_float, parse_constant=_reject_constant,
        )
    except ProviderInstallationReceiptV2Error:
        raise
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ProviderInstallationReceiptV2Error("Receipt JSON is malformed") from exc
    if not isinstance(document, dict) or set(document) != {"payload", "envelope"}:
        raise ProviderInstallationReceiptV2Error("Receipt wire document must contain payload and envelope only")
    payload, envelope = document["payload"], document["envelope"]
    if not isinstance(payload, dict) or not isinstance(envelope, dict):
        raise ProviderInstallationReceiptV2Error("Receipt payload and envelope must be objects")
    if set(envelope) != {"algorithm", "key_id", "value"}:
        raise ProviderInstallationReceiptV2Error("Receipt signature envelope fields are invalid")
    if envelope["algorithm"] != "Ed25519":
        raise ProviderInstallationReceiptV2Error("unsupported Receipt signature algorithm")
    if not isinstance(envelope["key_id"], str) or not envelope["key_id"].strip():
        raise ProviderInstallationReceiptV2Error("Receipt signing key id is missing")
    if not isinstance(envelope["value"], str) or not _B64URL.fullmatch(envelope["value"]):
        raise ProviderInstallationReceiptV2Error("Receipt signature encoding is invalid")
    return ProviderInstallationReceiptV2(
        payload=payload,
        envelope=ReceiptV2Envelope(**envelope),
        raw_sha256=hashlib.sha256(raw_bytes).hexdigest(),
    )

def canonical_receipt_v2_payload(payload: Mapping[str, Any]) -> bytes:
    if not isinstance(payload, Mapping) or set(payload) != _TOP:
        raise ProviderInstallationReceiptV2Error("Receipt v2 payload fields do not match the frozen contract")
    if payload.get("schema") != "n2e.installation-receipt.v2":
        raise ProviderInstallationReceiptV2Error("unsupported Receipt schema")
    for section, fields in _CHILD_FIELDS.items():
        value: Any = payload
        for part in section.split("."):
            value = value.get(part) if isinstance(value, Mapping) else None
        required = _REQUIRED[section]
        if not isinstance(value, Mapping) or not required.issubset(value) or set(value) - fields:
            raise ProviderInstallationReceiptV2Error(f"Receipt v2 {section} fields are invalid")
    for name in ("receipt_id", "issuer_id"):
        if not isinstance(payload[name], str) or not payload[name] or payload[name] != payload[name].strip():
            raise ProviderInstallationReceiptV2Error(f"Receipt {name} is invalid")
    for section, fields in _CHILD_FIELDS.items():
        value: Any = payload
        for part in section.split("."):
            value = value[part]
        for name, item in value.items():
            if isinstance(item, float):
                raise ProviderInstallationReceiptV2Error("floating-point values are forbidden")
            if name.endswith(("sha256",)) and (not isinstance(item, str) or not _SHA256.fullmatch(item)):
                raise ProviderInstallationReceiptV2Error(f"invalid SHA-256 field: {section}.{name}")
            if name in {"release_sequence", "trust_bundle_sequence", "install_sequence", "revision", "wheel_size", "file_count", "total_bytes"}:
                if section == "source" and name == "revision":
                    if not isinstance(item, str) or re.fullmatch(r"[0-9a-f]{40,64}", item) is None:
                        raise ProviderInstallationReceiptV2Error("invalid source revision")
                elif isinstance(item, bool) or not isinstance(item, int) or item < 1:
                    raise ProviderInstallationReceiptV2Error(f"invalid positive integer: {section}.{name}")
            if isinstance(item, str) and (not item or item != item.strip()):
                raise ProviderInstallationReceiptV2Error(f"non-canonical text: {section}.{name}")
    if payload["build"]["commit"] != payload["source"]["revision"]:
        raise ProviderInstallationReceiptV2Error("Receipt source/build commit mismatch")
    if payload["inventory"]["schema"] != "n2e.installed-inventory.v1":
        raise ProviderInstallationReceiptV2Error("unsupported Inventory schema")
    if payload["inventory"].get("normalization_version", "n2e.inventory-path-normalization.v1") != "n2e.inventory-path-normalization.v1":
        raise ProviderInstallationReceiptV2Error("unsupported Inventory normalization")
    if payload["installation"]["toolchain_sha256"] != payload["transaction"]["toolchain_sha256"]:
        raise ProviderInstallationReceiptV2Error("installation and transaction toolchain digests differ")
    issued = _parse_time(payload["issued_at"], "issued_at")
    not_before = _parse_time(payload["validity"]["not_before"], "not_before")
    expires = _parse_time(payload["validity"]["expires_at"], "expires_at")
    started = _parse_time(payload["transaction"]["started_at"], "transaction.started_at")
    completed = _parse_time(payload["transaction"]["completed_at"], "transaction.completed_at")
    inventory_generated = _parse_time(payload["inventory"]["generated_at"], "inventory.generated_at")
    if not (started <= completed <= inventory_generated <= issued and issued <= not_before < expires):
        raise ProviderInstallationReceiptV2Error("Receipt timestamps are inconsistent")
    try:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise ProviderInstallationReceiptV2Error("Receipt payload is not canonical JSON data") from exc


def _parse_time(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value or not value.endswith("Z"):
        raise ProviderInstallationReceiptV2Error(f"{field} timestamp must be UTC RFC 3339 with Z")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ProviderInstallationReceiptV2Error(f"{field} timestamp is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ProviderInstallationReceiptV2Error(f"{field} timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def verify_receipt_v2(
    receipt: ProviderInstallationReceiptV2,
    *,
    trust_bundle_verifier: ReceiptV2TrustBundleVerifier,
    ras_verifier: ReceiptV2ReleaseApprovalVerifier,
    provider_policy: Any,
    install_root: str | Path,
    expected_deployment_id: str,
    expected_environment_id: str,
    expected_target: Mapping[str, str],
    expected_installation_id: str,
    expected_target_id: str,
    expected_install_root_id: str,
    expected_inventory_target: Mapping[str, str],
    state: ReceiptV2SequenceState,
    trust_root_id: str,
    inventory_source: ReceiptV2InventorySource,
    now: datetime | None = None,
    commit_state: bool = True,
) -> None:
    """Verify Receipt v2, signed RAS, Trust Bundle, Inventory and all sequence scopes."""
    try:
        if not isinstance(receipt, ProviderInstallationReceiptV2):
            raise ProviderInstallationReceiptV2Error("Receipt v2 object is required")
        if not all(callable(getattr(value, method, None)) for value, method in (
            (trust_bundle_verifier, "verify_current_bundle"),
            (ras_verifier, "verify_release_approval"),
            (inventory_source, "read_inventory"),
            (state, "accept_verified"),
            (state, "get_trust_bundle_checkpoint"),
        )):
            raise ProviderInstallationReceiptV2Error("Trust, RAS, Inventory, or sequence adapter is incomplete")
        if not _SHA256.fullmatch(receipt.raw_sha256):
            raise ProviderInstallationReceiptV2Error("Receipt wire digest is invalid")

        payload = receipt.payload
        canonical = canonical_receipt_v2_payload(payload)
        signature = base64.urlsafe_b64decode(
            receipt.envelope.value + "=" * ((4 - len(receipt.envelope.value) % 4) % 4)
        )
        if len(signature) != 64:
            raise ProviderInstallationReceiptV2Error("Ed25519 signature must be 64 bytes")

        approval = payload["approval"]
        trust_snapshot = trust_bundle_verifier.verify_current_bundle(
            expected_root_id=trust_root_id,
            expected_sequence=approval["trust_bundle_sequence"],
        )
        if (
            not isinstance(trust_snapshot, VerifiedTrustBundle)
            or trust_snapshot.root_id != trust_root_id
            or trust_snapshot.sequence != approval["trust_bundle_sequence"]
            or not _SHA256.fullmatch(trust_snapshot.canonical_sha256)
        ):
            raise ProviderInstallationReceiptV2Error("Trust Bundle identity or sequence mismatch")
        receipt_key_record = trust_snapshot.keys.get(receipt.envelope.key_id)
        if (
            receipt_key_record is None
            or receipt_key_record.issuer_id != payload["issuer_id"]
            or receipt_key_record.purpose != "INSTALLATION_RECEIPT"
        ):
            raise ProviderInstallationReceiptV2Error("Receipt signing key issuer or purpose mismatch")
        receipt_public_key = trust_snapshot.get_public_key(
            receipt.envelope.key_id, "INSTALLATION_RECEIPT"
        )
        if not isinstance(receipt_public_key, bytes) or len(receipt_public_key) != 32:
            raise ProviderInstallationReceiptV2Error(
                "Receipt key is not active for INSTALLATION_RECEIPT in the verified Trust Bundle"
            )
        Ed25519PublicKey.from_public_bytes(receipt_public_key).verify(signature, canonical)

        verified_ras = ras_verifier.verify_release_approval(
            ras_sha256=approval["ras_sha256"],
            approval_id=approval["approval_id"],
            trust_snapshot=trust_snapshot,
        )
        if not isinstance(verified_ras, VerifiedReleaseApproval):
            raise ProviderInstallationReceiptV2Error("RAS verifier did not return authenticated approval")
        if provider_policy is None:
            raise ProviderInstallationReceiptV2Error("approved Provider artifact policy is required")
        canonical_name = lambda value: re.sub(r"[-_.]+", "-", value).lower() if isinstance(value, str) else ""
        if (
            canonical_name(getattr(provider_policy, "distribution_name", None))
                != canonical_name(verified_ras.package_name)
            or getattr(provider_policy, "distribution_version", None) != verified_ras.package_version
            or getattr(provider_policy, "entry_point_group", None) != verified_ras.entry_point_group
            or getattr(provider_policy, "entry_point_name", None) != verified_ras.entry_point_name
            or getattr(provider_policy, "entry_point_value", None) != verified_ras.entry_point_value
        ):
            raise ProviderInstallationReceiptV2Error("deployment Provider policy differs from signed RAS")

        artifact = payload["artifact"]
        source = payload["source"]
        build = payload["build"]
        policy = payload["policy"]
        entry = payload["inventory"]["entry_point"]
        ras_expected = {
            "canonical_sha256": approval["ras_sha256"],
            "approval_id": approval["approval_id"],
            "issuer_id": payload["issuer_id"],
            "release_sequence": approval["release_sequence"],
            "trust_bundle_sequence": approval["trust_bundle_sequence"],
            "package_name": artifact["package_name"],
            "package_version": artifact["package_version"],
            "wheel_sha256": artifact["wheel_sha256"],
            "wheel_size": artifact["wheel_size"],
            "dependency_lock_sha256": artifact["dependency_lock_sha256"],
            "source_id": source["source_id"],
            "source_revision": source["revision"],
            "build_id": build["build_id"],
            "build_commit": build["commit"],
            "provenance_sha256": build["provenance_sha256"],
            "policy_id": policy["policy_id"],
            "policy_revision": policy["revision"],
            "policy_sha256": policy["sha256"],
        }
        for field, expected in ras_expected.items():
            if getattr(verified_ras, field) != expected:
                raise ProviderInstallationReceiptV2Error(f"Receipt/RAS binding mismatch: {field}")
        if (
            not isinstance(verified_ras.channel, str)
            or not verified_ras.channel.strip()
            or dict(verified_ras.target) != {
                key: expected_target.get(key)
                for key in ("python_implementation", "python_version", "abi", "platform")
            }
        ):
            raise ProviderInstallationReceiptV2Error("Receipt target or release channel differs from signed RAS")
        if build["commit"] != source["revision"]:
            raise ProviderInstallationReceiptV2Error("Receipt source/build commit mismatch")
        if (
            entry["group"] != verified_ras.entry_point_group
            or entry["name"] != verified_ras.entry_point_name
            or entry["value"] != verified_ras.entry_point_value
        ):
            raise ProviderInstallationReceiptV2Error("Receipt Entry Point does not match verified RAS")

        installation = payload["installation"]
        target = payload["target"]
        receipt_target_fields = {"python_implementation", "python_version", "abi", "platform"}
        inventory_target_fields = receipt_target_fields | {"os_build", "filesystem_identity"}
        if (
            set(expected_target) != receipt_target_fields
            or any(not isinstance(value, str) or not value.strip() for value in expected_target.values())
            or set(expected_inventory_target) != inventory_target_fields
            or any(not isinstance(value, str) or not value.strip() for value in expected_inventory_target.values())
            or any(expected_inventory_target[key] != expected_target[key] for key in receipt_target_fields)
            or not isinstance(expected_installation_id, str) or not expected_installation_id.strip()
            or not isinstance(expected_target_id, str) or not expected_target_id.strip()
            or not isinstance(expected_install_root_id, str) or not expected_install_root_id.strip()
            or not isinstance(expected_deployment_id, str) or not expected_deployment_id.strip()
            or not isinstance(expected_environment_id, str) or not expected_environment_id.strip()
            or installation["installation_id"] != expected_installation_id
            or installation["target_id"] != expected_target_id
            or target["install_root_id"] != expected_install_root_id
            or any(target[key] != value for key, value in expected_target.items())
        ):
            raise ProviderInstallationReceiptV2Error("Receipt target or installation binding mismatch")

        target_context_payload = {
            "installation_id": expected_installation_id,
            "target_id": expected_target_id,
            "install_root_id": expected_install_root_id,
            "deployment_id": expected_deployment_id,
            "environment_id": expected_environment_id,
            **dict(expected_inventory_target),
        }
        target_context_canonical = json.dumps(
            target_context_payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        computed_target_context_sha256 = hashlib.sha256(target_context_canonical).hexdigest()
        if installation["target_context_sha256"] != computed_target_context_sha256:
            raise ProviderInstallationReceiptV2Error(
                "Receipt target context digest differs from independently computed Writer context"
            )

        current = now or datetime.now(timezone.utc)
        if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
            raise ProviderInstallationReceiptV2Error("verification clock must be timezone-aware")
        current = current.astimezone(timezone.utc)
        if (
            current < _parse_time(payload["validity"]["not_before"], "not_before")
            or current >= _parse_time(payload["validity"]["expires_at"], "expires_at")
        ):
            raise ProviderInstallationReceiptV2Error("Receipt is outside its validity window")

        if commit_state:
            if not state.accept_verified(
                root_id=trust_root_id,
                trust_bundle_sequence=approval["trust_bundle_sequence"],
                trust_bundle_sha256=trust_snapshot.canonical_sha256,
                release_scope=f"{verified_ras.channel}:{artifact['package_name'].lower()}",
                release_sequence=approval["release_sequence"],
                release_approval_sha256=verified_ras.canonical_sha256,
                install_scope=f"{expected_installation_id}:{expected_target_id}",
                install_sequence=installation["install_sequence"],
                receipt_id=payload["receipt_id"],
                receipt_sha256=receipt.raw_sha256,
            ):
                raise ProviderInstallationReceiptV2Error(
                    "Trust, release, installation, or Receipt replay detected"
                )

        inv_claim = payload["inventory"]
        manifest_ref = inv_claim.get("manifest_ref")
        if not isinstance(manifest_ref, str) or not manifest_ref:
            raise ProviderInstallationReceiptV2Error("authenticated Inventory reference is missing")
        inventory_raw = inventory_source.read_inventory(manifest_ref, inv_claim["sha256"])
        from ai_kiwoom_gateway.capture.provider_inventory import load_inventory_json
        inventory_doc = load_inventory_json(inventory_raw)
        inventory_digest = installed_inventory_sha256(inventory_doc)
        if (
            inventory_digest != inv_claim["sha256"]
            or len(inventory_doc["files"]) != inv_claim["file_count"]
            or inventory_doc["summary"]["total_bytes"] != inv_claim["total_bytes"]
            or inventory_doc["entry_point"] != inv_claim["entry_point"]
            or inventory_doc["generated_at"] != inv_claim["generated_at"]
            or inv_claim.get("normalization_version", "n2e.inventory-path-normalization.v1")
                != inventory_doc["normalization"]["id"]
            or inventory_doc["installation"]["installation_id"] != expected_installation_id
            or inventory_doc["installation"]["target_id"] != expected_target_id
            or inventory_doc["installation"]["install_root_id"] != expected_install_root_id
            or any(
                inventory_doc["target"].get(key) != value
                for key, value in expected_inventory_target.items()
            )
            or re.sub(r"[-_.]+", "-", inventory_doc["distribution"]["name"]).lower()
                != re.sub(r"[-_.]+", "-", artifact["package_name"]).lower()
            or inventory_doc["distribution"]["version"] != artifact["package_version"]
            or inventory_doc["artifact"]["wheel_sha256"] != artifact["wheel_sha256"]
        ):
            raise ProviderInstallationReceiptV2Error("Receipt and Inventory claims differ")
        verify_installed_inventory(
            install_root, inventory_doc, expected_sha256=inv_claim["sha256"]
        )

    except ProviderInstallationReceiptV2Error:
        raise
    except (
        InvalidSignature, ValueError, TypeError, KeyError, OSError,
        InstalledInventoryError, binascii.Error,
    ) as exc:
        raise ProviderInstallationReceiptV2Error("Receipt v2 verification failed") from exc
    except Exception as exc:
        raise ProviderInstallationReceiptV2Error("Receipt v2 verification failed closed") from exc

