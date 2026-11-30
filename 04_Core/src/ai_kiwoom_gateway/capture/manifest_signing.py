"""Writer-manifest Ed25519 signing and pinned-key verification.

Private keys are supplied by an external protected-key provider. This module
never generates, persists, or discovers signing keys.
"""
from __future__ import annotations

import base64
import binascii
import secrets
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import entry_points
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Protocol, cast

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactAttestation,
    ProviderArtifactAttestationVerifier,
    ProviderArtifactPolicy,
    ProviderProvenanceError,
    ProviderInstallationContext,
    ProviderInstallationReceipt,
    ProviderInstallationReceiptSource,
    ProviderInstallationReceiptTrust,
    ProviderInstallationState,
    canonical_distribution_name,
    verify_provider_installation_provenance,
    verify_provider_installation_receipt,
)

from ai_kiwoom_gateway.storage.sqlite_identity import (
    WINDOWS_HANDLE_IDENTITY_METHOD,
    _verified_database_identity,
)

SIGNATURE_FIELD = "manifest_signature"
PAYLOAD_FIELDS = frozenset(
    {
        "manifest_schema_version",
        "status",
        "environment",
        "read_only",
        "execution_enabled",
        "direct_runtime_auto_promotion",
        "session_id",
        "capture_date_kst",
        "created_at",
        "db_path",
        "database_identity",
        "writer_code_identity",
        "payload_content_readback",
        "captures",
    }
)


class ManifestVerificationError(ValueError):
    """A Writer manifest is incomplete, untrusted, stale, or modified."""


class ManifestSigner(Protocol):
    key_id: str

    def sign(self, payload: bytes) -> bytes: ...


class ManifestSignerProvider(Protocol):
    """External protected-key provider; key material stays outside this package."""

    def get_manifest_signer(self) -> ManifestSigner: ...


ManifestSignerProviderFactory = Callable[[], ManifestSignerProvider]


@dataclass(frozen=True, slots=True)
class ManifestTrustRecord:
    """Public trust metadata provisioned independently of the signer Provider."""

    key_id: str
    algorithm: str
    public_key: bytes
    status: str
    not_before: datetime
    not_after: datetime


class ManifestTrustRegistry(Protocol):
    """Read-only lookup contract for independently trusted public keys."""

    def get_record(self, key_id: str) -> ManifestTrustRecord | None: ...


class ManifestSignerProviderError(RuntimeError):
    """No unique, usable protected Writer signing provider is configured."""


MANIFEST_SIGNER_PROVIDER_ENTRY_POINT = "ai_kiwoom_gateway.writer_manifest_signer_provider"


def load_manifest_signer_provider(
    *,
    policy: ProviderArtifactPolicy | None = None,
    installation_context: ProviderInstallationContext | None = None,
    receipt_source: ProviderInstallationReceiptSource | None = None,
    receipt_trust: ProviderInstallationReceiptTrust | None = None,
    installation_state: ProviderInstallationState | None = None,
    receipt_version: int = 1,
    receipt_v2_verifier: Callable[[], None] | None = None,
    receipt_v2_preload_guard: Callable[[], None] | None = None,
) -> ManifestSignerProvider:
    """Load the one Writer signer Provider only after signed receipt verification.

    Trust roots, authenticated receipt source and monotonic state are all
    deployment-owned. This function supplies no default backend or trust root.
    """
    if receipt_version not in (1, 2) or isinstance(receipt_version, bool):
        raise ManifestSignerProviderError("unsupported installation Receipt version")
    if receipt_version == 2:
        # Receipt v2 is a separate installed-artifact acceptance contract.
        # Do not silently fall back to preparation-only Receipt v1.
        if not callable(receipt_v2_verifier):
            raise ManifestSignerProviderError(
                "Receipt v2 verifier and authenticated RAS/Trust Bundle/Inventory adapters "
                "are required; fail closed before Entry Point discovery"
            )
        try:
            receipt_v2_verifier()
        except Exception as exc:
            raise ManifestSignerProviderError(
                "Receipt v2 pre-load verification failed; Provider loading blocked"
            ) from exc
        if policy is None:
            raise ManifestSignerProviderError(
                "Receipt v2 Provider metadata policy is required"
            )
        try:
            candidates = list(entry_points(group=MANIFEST_SIGNER_PROVIDER_ENTRY_POINT))
            if len(candidates) != 1:
                raise ManifestSignerProviderError(
                    "exactly one protected Writer manifest signer provider must be installed"
                )
            candidate = candidates[0]
            distribution = getattr(candidate, "dist", None)
            if (
                getattr(candidate, "group", None) != policy.entry_point_group
                or getattr(candidate, "name", None) != policy.entry_point_name
                or getattr(candidate, "value", None) != policy.entry_point_value
                or distribution is None
                or canonical_distribution_name(distribution.metadata.get("Name"))
                    != canonical_distribution_name(policy.distribution_name)
                or distribution.version != policy.distribution_version
            ):
                raise ManifestSignerProviderError(
                    "Receipt v2 installed distribution or Entry Point does not match policy"
                )
            if receipt_v2_preload_guard is not None:
                try:
                    receipt_v2_preload_guard()
                except Exception as exc:
                    raise ManifestSignerProviderError(
                        "Receipt v2 filesystem pre-load guard failed; Provider loading blocked"
                    ) from exc
            factory = candidate.load()
            if not callable(factory):
                raise TypeError("provider entry point is not a factory")
            provider = factory()
            if not callable(getattr(provider, "get_manifest_signer", None)):
                raise ManifestSignerProviderError(
                    "Receipt v2 protected Provider has an invalid interface"
                )
            return cast(ManifestSignerProvider, provider)
        except ManifestSignerProviderError:
            raise
        except Exception as exc:
            raise ManifestSignerProviderError(
                "Receipt v2 verified Provider could not be loaded"
            ) from exc
    if any(value is None for value in (
        policy, installation_context, receipt_source, receipt_trust, installation_state
    )):
        raise ManifestSignerProviderError(
            "deployment policy, installation context, receipt source, receipt trust, "
            "and monotonic installation state are required; fail closed"
        )
    try:
        receipt = receipt_source.read_receipt(installation_context.installation_id)
        verify_provider_installation_receipt(
            receipt,
            policy=policy,
            context=installation_context,
            trust=receipt_trust,
            state=installation_state,
            commit_state=False,
        )
        candidates = list(entry_points(group=MANIFEST_SIGNER_PROVIDER_ENTRY_POINT))
        if len(candidates) != 1:
            raise ManifestSignerProviderError(
                "exactly one protected Writer manifest signer provider must be installed"
            )
        verify_provider_installation_provenance(
            candidates[0],
            policy=policy,
            receipt=receipt,
            context=installation_context,
            trust=receipt_trust,
            state=installation_state,
            commit_state=False,
        )
        factory = candidates[0].load()
        if not callable(factory):
            raise TypeError("provider entry point is not a factory")
        provider = factory()
    except ManifestSignerProviderError:
        raise
    except ProviderProvenanceError as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest provider installation provenance was rejected"
        ) from exc
    except Exception as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest signer provider could not be created"
        ) from exc
    if not callable(getattr(provider, "get_manifest_signer", None)):
        raise ManifestSignerProviderError(
            "protected Writer manifest signer provider has an invalid interface"
        )
    try:
        # Consume the one-time monotonic receipt only after the Entry Point,
        # factory, and returned provider interface have passed validation.
        verify_provider_installation_receipt(
            receipt,
            policy=policy,
            context=installation_context,
            trust=receipt_trust,
            state=installation_state,
            commit_state=True,
        )
    except ProviderProvenanceError as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest installation receipt could not be consumed"
        ) from exc
    return cast(ManifestSignerProvider, provider)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _trusted_record(registry: ManifestTrustRegistry, key_id: str) -> ManifestTrustRecord:
    try:
        record = registry.get_record(key_id)
    except Exception as exc:
        raise ManifestSignerProviderError("Writer Manifest trust registry lookup failed") from exc
    if not isinstance(record, ManifestTrustRecord):
        raise ManifestSignerProviderError("Writer signing key is not registered; fail closed")
    now = _utc_now()
    if (
        record.key_id != key_id
        or record.algorithm != "Ed25519"
        or not isinstance(record.public_key, bytes)
        or len(record.public_key) != 32
        or record.status != "ACTIVE"
        or record.not_before.tzinfo is None
        or record.not_after.tzinfo is None
        or record.not_before.utcoffset() is None
        or record.not_after.utcoffset() is None
        or now < record.not_before
        or now >= record.not_after
        or record.not_before >= record.not_after
    ):
        raise ManifestSignerProviderError("Writer signing key trust policy rejected the key")
    return record


def resolve_manifest_signer(
    provider: ManifestSignerProvider | None,
    *,
    trust_registry: ManifestTrustRegistry,
) -> ManifestSigner:
    """Resolve a signer and verify a fresh challenge with an independent trust record."""
    if provider is None:
        raise ManifestSignerProviderError(
            "protected Writer manifest signer provider is required; fail closed"
        )
    get_signer = getattr(provider, "get_manifest_signer", None)
    if not callable(get_signer):
        raise ManifestSignerProviderError(
            "protected Writer manifest signer provider has an invalid interface"
        )
    try:
        signer = get_signer()
    except Exception as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest signer could not be obtained"
        ) from exc
    key_id = getattr(signer, "key_id", None)
    if (
        not isinstance(key_id, str)
        or not key_id.strip()
        or not callable(getattr(signer, "sign", None))
    ):
        raise ManifestSignerProviderError(
            "protected Writer manifest signer has an invalid interface"
        )
    record = _trusted_record(trust_registry, key_id)
    challenge = b"ai-kiwoom-gateway-writer-manifest-provider-check-v1:" + secrets.token_bytes(32)
    try:
        signature = signer.sign(challenge)
        Ed25519PublicKey.from_public_bytes(record.public_key).verify(signature, challenge)
    except (InvalidSignature, ValueError, TypeError) as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest signer challenge verification failed"
        ) from exc
    except Exception as exc:
        raise ManifestSignerProviderError(
            "protected Writer manifest signer self-check failed"
        ) from exc
    return cast(ManifestSigner, signer)


class Ed25519ManifestSigner:
    """Thin signer wrapper around a caller-supplied protected private key."""

    def __init__(self, key_id: str, private_key: Ed25519PrivateKey) -> None:
        if not key_id or not isinstance(private_key, Ed25519PrivateKey):
            raise ValueError("a key id and externally supplied Ed25519 private key are required")
        self.key_id = key_id
        self._private_key = private_key

    def sign(self, payload: bytes) -> bytes:
        return self._private_key.sign(payload)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ManifestVerificationError("manifest contains a duplicate JSON key")
        result[key] = value
    return result


def load_manifest_json(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ManifestVerificationError("manifest JSON is invalid") from exc
    if not isinstance(value, dict):
        raise ManifestVerificationError("manifest root must be an object")
    return value


def _canonical_payload(manifest: Mapping[str, Any]) -> bytes:
    payload = {key: value for key, value in manifest.items() if key != SIGNATURE_FIELD}
    if set(payload) != PAYLOAD_FIELDS:
        missing = PAYLOAD_FIELDS - set(payload)
        unknown = set(payload) - PAYLOAD_FIELDS
        raise ManifestVerificationError(
            f"manifest payload fields invalid (missing={sorted(missing)}, unknown={sorted(unknown)})"
        )
    try:
        return json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ManifestVerificationError("manifest payload is not canonical JSON data") from exc


def _validate_payload(payload: Mapping[str, Any]) -> Mapping[str, str]:
    if payload["manifest_schema_version"] != 1:
        raise ManifestVerificationError("unsupported manifest schema version")
    if (
        payload["status"] != "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS"
        or payload["environment"] != "PRODUCTION"
        or payload["read_only"] is not True
        or payload["execution_enabled"] is not False
        or payload["direct_runtime_auto_promotion"] is not False
        or payload["payload_content_readback"] is not False
    ):
        raise ManifestVerificationError("manifest safety or capture status is invalid")
    for field in ("session_id", "capture_date_kst", "writer_code_identity", "db_path"):
        if not isinstance(payload[field], str) or not payload[field].strip():
            raise ManifestVerificationError(f"manifest {field} is missing")
    try:
        created = datetime.fromisoformat(str(payload["created_at"]))
    except ValueError as exc:
        raise ManifestVerificationError("manifest creation time is invalid") from exc
    if created.tzinfo is None or created.utcoffset() is None:
        raise ManifestVerificationError("manifest creation time must be timezone-aware")

    captures = payload["captures"]
    if not isinstance(captures, list) or not captures:
        raise ManifestVerificationError("manifest capture identifiers are missing")
    for item in captures:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("capture_id"), str)
            or not item["capture_id"].strip()
            or isinstance(item.get("store_sequence"), bool)
            or not isinstance(item.get("store_sequence"), int)
        ):
            raise ManifestVerificationError("manifest contains incomplete capture identifiers")

    identity = payload["database_identity"]
    fields = (
        "database_name", "database_path", "identity_method", "volume_serial",
        "file_index", "identity_key",
    )
    if not isinstance(identity, dict) or any(
        not isinstance(identity.get(key), str) or not identity[key].strip()
        for key in fields
    ):
        raise ManifestVerificationError("manifest Writer database identity is incomplete")
    if (
        identity["database_name"] != "main"
        or identity["identity_method"] != WINDOWS_HANDLE_IDENTITY_METHOD
        or identity["identity_key"] != f"{identity['volume_serial']}:{identity['file_index']}"
    ):
        raise ManifestVerificationError("manifest Writer database identity is invalid")
    try:
        identity_path = os.path.normcase(
            os.fspath(Path(identity["database_path"]).expanduser().resolve(strict=False))
        )
        manifest_path = os.path.normcase(
            os.fspath(Path(payload["db_path"]).expanduser().resolve(strict=False))
        )
    except (OSError, ValueError) as exc:
        raise ManifestVerificationError("manifest canonical database path is invalid") from exc
    if identity_path != manifest_path:
        raise ManifestVerificationError("manifest database paths are inconsistent")
    return identity


def sign_writer_manifest(
    payload: Mapping[str, Any],
    signer: ManifestSigner,
) -> dict[str, Any]:
    """Return a signed copy; signer key material must come from a protected provider."""
    if SIGNATURE_FIELD in payload:
        raise ManifestVerificationError("manifest is already signed")
    _validate_payload(payload)
    canonical = _canonical_payload(payload)
    signature = signer.sign(canonical)
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise ManifestVerificationError("signer returned an invalid Ed25519 signature")
    return {
        **dict(payload),
        SIGNATURE_FIELD: {
            "algorithm": "Ed25519",
            "key_id": signer.key_id,
            "signature": base64.b64encode(signature).decode("ascii"),
        },
    }


def verify_writer_manifest(
    manifest: Mapping[str, Any],
    *,
    pinned_public_keys: Mapping[str, bytes],
    revoked_key_ids: frozenset[str] = frozenset(),
) -> Any:
    """Verify exact payload bytes against pinned Ed25519 keys, then mint identity."""
    if not isinstance(manifest, Mapping):
        raise ManifestVerificationError("manifest must be an object")
    envelope = manifest.get(SIGNATURE_FIELD)
    if not isinstance(envelope, dict) or set(envelope) != {"algorithm", "key_id", "signature"}:
        raise ManifestVerificationError("manifest signature is missing or malformed")
    if envelope["algorithm"] != "Ed25519":
        raise ManifestVerificationError("unsupported manifest signature algorithm")
    if not isinstance(envelope.get("signature"), str):
        raise ManifestVerificationError("manifest signature encoding is invalid")
    key_id = envelope["key_id"]
    if not isinstance(key_id, str) or not key_id or key_id in revoked_key_ids:
        raise ManifestVerificationError("manifest signing key is missing or revoked")
    public_bytes = pinned_public_keys.get(key_id)
    if not isinstance(public_bytes, bytes):
        raise ManifestVerificationError("manifest signing key is not pinned")
    try:
        signature = base64.b64decode(envelope["signature"], validate=True)
        if len(signature) != 64 or len(public_bytes) != 32:
            raise ValueError("invalid key or signature length")
        public_key = Ed25519PublicKey.from_public_bytes(public_bytes)
        public_key.verify(signature, _canonical_payload(manifest))
    except (binascii.Error, ValueError, InvalidSignature) as exc:
        raise ManifestVerificationError("manifest signature verification failed") from exc
    payload = {key: value for key, value in manifest.items() if key != SIGNATURE_FIELD}
    identity = _validate_payload(payload)
    return _verified_database_identity(identity)
