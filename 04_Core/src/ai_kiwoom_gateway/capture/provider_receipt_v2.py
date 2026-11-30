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
from typing import Any, Mapping, Protocol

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
class VerifiedTrustBundle:
    root_id: str
    sequence: int
    authenticated: bool


class ReceiptV2InventorySource(Protocol):
    """Read-only immutable inventory retrieval bound to its signed reference and digest."""

    def read_inventory(self, manifest_ref: str, expected_sha256: str) -> bytes: ...


class ReceiptV2SequenceState(Protocol):
    """One durable atomic CAS across the three independent sequence scopes."""

    def accept_verified(
        self, *, root_id: str, trust_bundle_sequence: int,
        release_scope: str, release_sequence: int,
        install_scope: str, install_sequence: int, receipt_id: str,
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


@dataclass(frozen=True, slots=True)
class ReceiptV2Envelope:
    algorithm: str
    key_id: str
    value: str


@dataclass(frozen=True, slots=True)
class ProviderInstallationReceiptV2:
    payload: Mapping[str, Any]
    envelope: ReceiptV2Envelope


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
        try:
            raw = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ProviderInstallationReceiptV2Error("Receipt must be UTF-8") from exc
    if not isinstance(raw, str):
        raise ProviderInstallationReceiptV2Error("Receipt must be UTF-8 text or bytes")
    try:
        document = json.loads(
            raw, object_pairs_hook=_unique_pairs,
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
    if not isinstance(value, str) or not value:
        raise ProviderInstallationReceiptV2Error(f"{field} timestamp is missing")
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
    trust: ReceiptV2Trust,
    verified_ras: VerifiedReleaseApproval | None,
    trust_bundle_verifier: ReceiptV2TrustBundleVerifier,
    ras_verifier: ReceiptV2ReleaseApprovalVerifier,
    inventory: Mapping[str, Any] | str | bytes | None,
    install_root: str | Path,
    expected_target_context_sha256: str,
    expected_target: Mapping[str, str],
    expected_installation_id: str,
    expected_target_id: str,
    expected_install_root_id: str,
    expected_inventory_target: Mapping[str, str],
    state: ReceiptV2SequenceState,
    trust_root_id: str,
    inventory_source: "ReceiptV2InventorySource",
    now: datetime | None = None,
    commit_state: bool = True,
) -> None:
    """Verify Receipt, its previously authenticated RAS binding and real file inventory."""
    try:
        if trust_bundle_verifier is None or ras_verifier is None or inventory_source is None:
            raise ProviderInstallationReceiptV2Error(
                "Trust Bundle verifier, RAS verifier, and authenticated Inventory source are required"
            )
        payload = receipt.payload
        trust_snapshot = trust_bundle_verifier.verify_current_bundle(
            expected_root_id=trust_root_id,
            expected_sequence=payload["approval"]["trust_bundle_sequence"],
        )
        if (
            not isinstance(trust_snapshot, VerifiedTrustBundle)
            or trust_snapshot.authenticated is not True
            or trust_snapshot.root_id != trust_root_id
            or trust_snapshot.sequence != payload["approval"]["trust_bundle_sequence"]
        ):
            raise ProviderInstallationReceiptV2Error("Trust Bundle identity, authenticity, or sequence mismatch")
        verified_ras = ras_verifier.verify_release_approval(
            ras_sha256=payload["approval"]["ras_sha256"],
            approval_id=payload["approval"]["approval_id"],
            trust_snapshot=trust_snapshot,
        )
        if not isinstance(verified_ras, VerifiedReleaseApproval):
            raise ProviderInstallationReceiptV2Error("RAS verifier did not return authenticated approval")
        canonical = canonical_receipt_v2_payload(payload)
        signature = base64.urlsafe_b64decode(receipt.envelope.value + "=" * ((4 - len(receipt.envelope.value) % 4) % 4))
        if len(signature) != 64:
            raise ProviderInstallationReceiptV2Error("Ed25519 signature must be 64 bytes")
        public_key = trust.get_public_key(receipt.envelope.key_id, "INSTALLATION_RECEIPT")
        if not isinstance(public_key, bytes) or len(public_key) != 32:
            raise ProviderInstallationReceiptV2Error("Receipt key is not trusted for INSTALLATION_RECEIPT")
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, canonical)

        approval = payload["approval"]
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
        if not isinstance(verified_ras.channel, str) or not verified_ras.channel.strip():
            raise ProviderInstallationReceiptV2Error("verified RAS release channel is missing")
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
            or installation["installation_id"] != expected_installation_id
            or installation["target_id"] != expected_target_id
            or installation["target_context_sha256"] != expected_target_context_sha256
            or target["install_root_id"] != expected_install_root_id
            or any(target[key] != value for key, value in expected_target.items())
        ):
            raise ProviderInstallationReceiptV2Error("Receipt target or installation binding mismatch")

        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise ProviderInstallationReceiptV2Error("verification clock must be timezone-aware")
        current = current.astimezone(timezone.utc)
        if current < _parse_time(payload["validity"]["not_before"], "not_before") or current >= _parse_time(payload["validity"]["expires_at"], "expires_at"):
            raise ProviderInstallationReceiptV2Error("Receipt is outside its validity window")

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
            or inv_claim.get("normalization_version", "n2e.inventory-path-normalization.v1") != inventory_doc["normalization"]["id"]
            or inventory_doc["installation"]["installation_id"] != expected_installation_id
            or inventory_doc["installation"]["target_id"] != expected_target_id
            or inventory_doc["installation"]["install_root_id"] != expected_install_root_id
            or any(inventory_doc["target"].get(key) != value for key, value in expected_inventory_target.items())
            or inventory_doc["distribution"]["name"].lower().replace("_", "-") != artifact["package_name"].lower().replace("_", "-")
            or inventory_doc["distribution"]["version"] != artifact["package_version"]
            or inventory_doc["artifact"]["wheel_sha256"] != artifact["wheel_sha256"]
        ):
            raise ProviderInstallationReceiptV2Error("Receipt and Inventory claims differ")
        verify_installed_inventory(install_root, inventory_doc, expected_sha256=inv_claim["sha256"])

        if commit_state:
            if not state.accept_verified(
                root_id=trust_root_id,
                trust_bundle_sequence=approval["trust_bundle_sequence"],
                release_scope=f"{artifact['package_name']}:{verified_ras.channel}",
                release_sequence=approval["release_sequence"],
                install_scope=f"{expected_installation_id}:{expected_target_id}",
                install_sequence=installation["install_sequence"],
                receipt_id=payload["receipt_id"],
            ):
                raise ProviderInstallationReceiptV2Error("Trust, release, or install sequence replay detected")
    except ProviderInstallationReceiptV2Error:
        raise
    except (InvalidSignature, ValueError, TypeError, KeyError, OSError, InstalledInventoryError, binascii.Error) as exc:
        raise ProviderInstallationReceiptV2Error("Receipt v2 verification failed") from exc
    except Exception as exc:
        raise ProviderInstallationReceiptV2Error("Receipt v2 verification failed closed") from exc
