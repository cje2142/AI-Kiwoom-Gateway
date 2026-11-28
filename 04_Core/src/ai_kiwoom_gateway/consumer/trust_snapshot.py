"""Consumer-owned signed trust snapshots for Writer Manifest verification.

This module defines only a deployment-injected trust contract. It deliberately
does not select a production registry, trust root, storage backend, or
anti-rollback persistence implementation.
"""
from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import MappingProxyType
from typing import Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestVerificationError,
    _unique_object,
)


class ConsumerTrustError(ValueError):
    """Consumer trust snapshot or key policy is invalid; fail closed."""


@dataclass(frozen=True, slots=True)
class ConsumerManifestTrustRecord:
    key_id: str
    algorithm: str
    public_key: bytes
    status: str
    not_before: datetime
    not_after: datetime
    provenance: str
    predecessor_key_id: str | None = None
    successor_key_id: str | None = None
    revocation_reference: str | None = None


@dataclass(frozen=True, slots=True)
class ConsumerManifestTrustSnapshot:
    schema_version: int
    registry_id: str
    authority_id: str
    audience: str
    revision: int
    issued_at: datetime
    expires_at: datetime
    records: tuple[ConsumerManifestTrustRecord, ...]
    signature_algorithm: str
    signing_key_id: str
    signature: bytes

    def payload(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "registry_id": self.registry_id,
            "authority_id": self.authority_id,
            "audience": self.audience,
            "revision": self.revision,
            "issued_at": _timestamp(self.issued_at),
            "expires_at": _timestamp(self.expires_at),
            "records": [
                {
                    "key_id": record.key_id,
                    "algorithm": record.algorithm,
                    "public_key": base64.b64encode(record.public_key).decode("ascii"),
                    "status": record.status,
                    "not_before": _timestamp(record.not_before),
                    "not_after": _timestamp(record.not_after),
                    "provenance": record.provenance,
                    "predecessor_key_id": record.predecessor_key_id,
                    "successor_key_id": record.successor_key_id,
                    "revocation_reference": record.revocation_reference,
                }
                for record in self.records
            ],
        }

    def canonical_bytes(self) -> bytes:
        return json.dumps(
            self.payload(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")


class ConsumerTrustRoot(Protocol):
    """Independent snapshot-signing public key source provisioned out of band."""

    def get_public_key(self, key_id: str) -> bytes | None: ...


class ConsumerTrustSnapshotSource(Protocol):
    """Read-only source for the current Consumer trust snapshot."""

    def read_snapshot(self) -> ConsumerManifestTrustSnapshot: ...


class ConsumerTrustContext:
    """Fully injected Consumer verification dependencies for one runtime boundary."""

    def __init__(
        self,
        *,
        snapshot_source: ConsumerTrustSnapshotSource,
        trust_root: ConsumerTrustRoot,
        policy: ConsumerTrustPolicy,
        revision_state: "ConsumerTrustRevisionState",
    ) -> None:
        if not callable(getattr(snapshot_source, "read_snapshot", None)):
            raise ConsumerTrustError("Consumer trust snapshot source is unavailable")
        if not callable(getattr(trust_root, "get_public_key", None)):
            raise ConsumerTrustError("Consumer trust root is unavailable")
        if not callable(getattr(revision_state, "accept_revision", None)):
            raise ConsumerTrustError("Consumer trust revision state is unavailable")
        validate_consumer_trust_policy(policy)
        self.snapshot_source = snapshot_source
        self.trust_root = trust_root
        self.policy = policy
        self.revision_state = revision_state

    def read_verified_snapshot(self) -> "VerifiedConsumerTrustSnapshot":
        try:
            raw = self.snapshot_source.read_snapshot()
        except Exception as exc:
            raise ConsumerTrustError("Consumer trust snapshot source read failed") from exc
        if not isinstance(raw, ConsumerManifestTrustSnapshot):
            raise ConsumerTrustError("Consumer trust source returned an invalid snapshot type")
        records = verify_consumer_trust_snapshot(
            raw, trust_root=self.trust_root, policy=self.policy
        )
        return VerifiedConsumerTrustSnapshot(raw, records)


@dataclass(frozen=True, slots=True)
class VerifiedConsumerTrustSnapshot:
    snapshot: ConsumerManifestTrustSnapshot
    records: Mapping[str, ConsumerManifestTrustRecord]


class ConsumerTrustRevisionState(Protocol):
    """Protected monotonic state; production implementation is owner supplied."""

    def accept_revision(
        self, registry_id: str, audience: str, revision: int
    ) -> bool:
        """Atomically accept only a revision higher than the persisted high-water mark.

        This single operation MUST compare and advance in one transaction or CAS.
        Implementations must reject duplicate/lower revisions and concurrent stale
        writers. A False result means replay, rollback, or concurrent advancement.
        """
        ...


@dataclass(frozen=True, slots=True)
class ConsumerTrustPolicy:
    expected_registry_id: str
    expected_authority_id: str
    expected_audience: str
    maximum_snapshot_age: timedelta
    maximum_clock_skew: timedelta = timedelta(seconds=60)


def _require_identifier(value: object, field: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ConsumerTrustError(f"{field} must be a non-empty canonical string")
    if len(value) > 256 or any(ord(ch) < 0x20 for ch in value):
        raise ConsumerTrustError(f"{field} is malformed")
    return value


def validate_consumer_trust_policy(policy: ConsumerTrustPolicy) -> None:
    if not isinstance(policy, ConsumerTrustPolicy):
        raise ConsumerTrustError("Consumer trust policy has an invalid type")
    _require_identifier(policy.expected_registry_id, "expected_registry_id")
    _require_identifier(policy.expected_authority_id, "expected_authority_id")
    _require_identifier(policy.expected_audience, "expected_audience")
    for field, value in (
        ("maximum_snapshot_age", policy.maximum_snapshot_age),
        ("maximum_clock_skew", policy.maximum_clock_skew),
    ):
        if not isinstance(value, timedelta) or value <= timedelta(0):
            raise ConsumerTrustError(f"{field} must be a positive duration")


def _timestamp(value: datetime) -> str:
    if not isinstance(value, datetime):
        raise ConsumerTrustError("trust timestamps must be datetime values")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ConsumerTrustError("trust timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _require_positive_revision(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConsumerTrustError("trust snapshot revision must be a positive integer")
    return value


def parse_consumer_trust_snapshot(raw: str) -> ConsumerManifestTrustSnapshot:
    if not isinstance(raw, str) or not raw:
        raise ConsumerTrustError("Consumer trust snapshot must be non-empty text")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, UnicodeError, ManifestVerificationError) as exc:
        raise ConsumerTrustError("Consumer trust snapshot JSON is invalid") from exc
    required = {
        "schema_version", "registry_id", "authority_id", "audience", "revision",
        "issued_at", "expires_at", "records", "signature",
    }
    if not isinstance(value, dict) or set(value) != required:
        raise ConsumerTrustError("Consumer trust snapshot fields are invalid")
    envelope = value["signature"]
    if not isinstance(envelope, dict) or set(envelope) != {
        "algorithm", "key_id", "value"
    }:
        raise ConsumerTrustError("Consumer trust snapshot signature envelope is invalid")
    records_raw = value["records"]
    if not isinstance(records_raw, list):
        raise ConsumerTrustError("Consumer trust snapshot records must be an array")
    if (
        isinstance(value["schema_version"], bool)
        or not isinstance(value["schema_version"], int)
        or isinstance(value["revision"], bool)
        or not isinstance(value["revision"], int)
    ):
        raise ConsumerTrustError("Consumer trust snapshot integer fields are invalid")
    for field in ("registry_id", "authority_id", "audience"):
        _require_identifier(value[field], field)
    _require_identifier(envelope["algorithm"], "signature.algorithm")
    _require_identifier(envelope["key_id"], "signature.key_id")
    if not isinstance(envelope["value"], str):
        raise ConsumerTrustError("Consumer trust snapshot signature value must be text")

    records: list[ConsumerManifestTrustRecord] = []
    for item in records_raw:
        if not isinstance(item, dict) or set(item) != {
            "key_id", "algorithm", "public_key", "status", "not_before",
            "not_after", "provenance", "predecessor_key_id", "successor_key_id",
            "revocation_reference",
        }:
            raise ConsumerTrustError("Consumer trust record fields are invalid")
        for field in ("key_id", "algorithm", "status", "provenance"):
            _require_identifier(item[field], f"record.{field}")
        for field in ("predecessor_key_id", "successor_key_id", "revocation_reference"):
            optional_value = item[field]
            if optional_value is not None:
                _require_identifier(optional_value, f"record.{field}")
        if not isinstance(item["public_key"], str):
            raise ConsumerTrustError("Consumer trust public key must be base64 text")
        try:
            public_key = base64.b64decode(item["public_key"], validate=True)
        except (binascii.Error, TypeError) as exc:
            raise ConsumerTrustError("Consumer trust public key encoding is invalid") from exc
        records.append(
            ConsumerManifestTrustRecord(
                key_id=item["key_id"],
                algorithm=item["algorithm"],
                public_key=public_key,
                status=item["status"],
                not_before=_parse_timestamp(item["not_before"]),
                not_after=_parse_timestamp(item["not_after"]),
                provenance=item["provenance"],
                predecessor_key_id=item["predecessor_key_id"],
                successor_key_id=item["successor_key_id"],
                revocation_reference=item["revocation_reference"],
            )
        )
    try:
        signature = base64.b64decode(envelope["value"], validate=True)
    except (binascii.Error, TypeError) as exc:
        raise ConsumerTrustError("Consumer trust snapshot signature encoding is invalid") from exc
    return ConsumerManifestTrustSnapshot(
        schema_version=value["schema_version"],
        registry_id=value["registry_id"],
        authority_id=value["authority_id"],
        audience=value["audience"],
        revision=value["revision"],
        issued_at=_parse_timestamp(value["issued_at"]),
        expires_at=_parse_timestamp(value["expires_at"]),
        records=tuple(records),
        signature_algorithm=envelope["algorithm"],
        signing_key_id=envelope["key_id"],
        signature=signature,
    )


def _parse_timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value:
        raise ConsumerTrustError("trust timestamp is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ConsumerTrustError("trust timestamp is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ConsumerTrustError("trust timestamp must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def verify_consumer_trust_snapshot(
    snapshot: ConsumerManifestTrustSnapshot,
    *,
    trust_root: ConsumerTrustRoot,
    policy: ConsumerTrustPolicy,
    now: datetime | None = None,
) -> Mapping[str, ConsumerManifestTrustRecord]:
    if not isinstance(snapshot, ConsumerManifestTrustSnapshot):
        raise ConsumerTrustError("Consumer trust snapshot has an invalid type")
    validate_consumer_trust_policy(policy)
    current = now or datetime.now(timezone.utc)
    if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
        raise ConsumerTrustError("verification time must be timezone-aware")
    current = current.astimezone(timezone.utc)
    if isinstance(snapshot.schema_version, bool) or not isinstance(snapshot.schema_version, int):
        raise ConsumerTrustError("Consumer trust snapshot schema version must be an integer")
    if snapshot.schema_version != 1:
        raise ConsumerTrustError("unsupported Consumer trust snapshot schema")
    _require_positive_revision(snapshot.revision)
    for field in ("registry_id", "authority_id", "audience"):
        _require_identifier(getattr(snapshot, field), field)
    if not isinstance(snapshot.records, tuple):
        raise ConsumerTrustError("Consumer trust snapshot records must be an immutable tuple")
    if not isinstance(snapshot.issued_at, datetime) or not isinstance(snapshot.expires_at, datetime):
        raise ConsumerTrustError("Consumer trust snapshot timestamps have invalid types")
    if not isinstance(snapshot.signature, bytes):
        raise ConsumerTrustError("Consumer trust snapshot signature must be bytes")
    if (
        snapshot.registry_id != policy.expected_registry_id
        or snapshot.authority_id != policy.expected_authority_id
        or snapshot.audience != policy.expected_audience
    ):
        raise ConsumerTrustError("Consumer trust snapshot authority or audience mismatch")
    if (
        snapshot.signature_algorithm != "Ed25519"
        or not isinstance(snapshot.signing_key_id, str)
        or not snapshot.signing_key_id.strip()
        or len(snapshot.signature) != 64
    ):
        raise ConsumerTrustError("Consumer trust snapshot signature metadata is invalid")
    if (
        snapshot.issued_at > current + policy.maximum_clock_skew
        or snapshot.expires_at <= current
        or snapshot.expires_at <= snapshot.issued_at
        or current - snapshot.issued_at > policy.maximum_snapshot_age
    ):
        raise ConsumerTrustError("Consumer trust snapshot is stale, expired, or future-issued")
    root_key = trust_root.get_public_key(snapshot.signing_key_id)
    if not isinstance(root_key, bytes) or len(root_key) != 32:
        raise ConsumerTrustError("Consumer trust snapshot signing root is unavailable")
    try:
        Ed25519PublicKey.from_public_bytes(root_key).verify(
            snapshot.signature,
            b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + snapshot.canonical_bytes(),
        )
    except (InvalidSignature, ValueError) as exc:
        raise ConsumerTrustError("Consumer trust snapshot signature verification failed") from exc

    records: dict[str, ConsumerManifestTrustRecord] = {}
    for record in snapshot.records:
        if not isinstance(record, ConsumerManifestTrustRecord):
            raise ConsumerTrustError("Consumer trust snapshot record has an invalid type")
        if not isinstance(record.not_before, datetime) or not isinstance(record.not_after, datetime):
            raise ConsumerTrustError("Consumer trust record validity timestamps have invalid types")
        if (
            record.not_before.tzinfo is None or record.not_before.utcoffset() is None
            or record.not_after.tzinfo is None or record.not_after.utcoffset() is None
        ):
            raise ConsumerTrustError("Consumer trust record validity timestamps must be timezone-aware")
        for field in ("key_id", "algorithm", "status", "provenance"):
            _require_identifier(getattr(record, field), f"record.{field}")
        for field in ("predecessor_key_id", "successor_key_id", "revocation_reference"):
            value = getattr(record, field)
            if value is not None:
                _require_identifier(value, f"record.{field}")
        if (
            not isinstance(record.key_id, str)
            or not record.key_id.strip()
            or record.key_id in records
            or record.algorithm != "Ed25519"
            or not isinstance(record.public_key, bytes)
            or len(record.public_key) != 32
            or record.status not in {"ACTIVE", "INACTIVE", "REVOKED"}
            or not isinstance(record.provenance, str)
            or not record.provenance.strip()
            or record.not_before >= record.not_after
        ):
            raise ConsumerTrustError("Consumer trust snapshot contains an invalid key record")
        records[record.key_id] = record

    # Validation is pure: parsing and authenticating a snapshot never changes
    # persistent revision state. The caller commits only after Manifest checks.
    return MappingProxyType(records)


def commit_consumer_trust_revision(
    snapshot: ConsumerManifestTrustSnapshot,
    revision_state: ConsumerTrustRevisionState,
) -> None:
    """Atomically commit an authenticated snapshot revision after Manifest acceptance.

    The backend operation must compare against and advance the persisted high-water
    mark atomically, rejecting replay, rollback and concurrent stale writers.
    """
    if not revision_state.accept_revision(
        snapshot.registry_id, snapshot.audience, snapshot.revision
    ):
        raise ConsumerTrustError(
            "Consumer trust snapshot revision rollback, replay, or concurrent stale revision"
        )


def resolve_consumer_manifest_key(
    key_id: str,
    records: Mapping[str, ConsumerManifestTrustRecord],
    *,
    now: datetime | None = None,
) -> bytes:
    _require_identifier(key_id, "Manifest key_id")
    current = now or datetime.now(timezone.utc)
    if not isinstance(current, datetime) or current.tzinfo is None or current.utcoffset() is None:
        raise ConsumerTrustError("verification time must be timezone-aware")
    record = records.get(key_id)
    if record is None:
        raise ConsumerTrustError("Consumer Manifest signing key is unknown")
    if (
        record.status != "ACTIVE"
        or record.algorithm != "Ed25519"
        or len(record.public_key) != 32
        or current.astimezone(timezone.utc) < record.not_before
        or current.astimezone(timezone.utc) >= record.not_after
    ):
        raise ConsumerTrustError("Consumer Manifest signing key is inactive, revoked, or outside validity")
    return record.public_key
