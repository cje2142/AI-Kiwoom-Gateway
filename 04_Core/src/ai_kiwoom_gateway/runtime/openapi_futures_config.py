"""Pure immutable configuration contract for OpenAPI Futures Storage.

This module accepts an already-authorized StorageTargetPaths value and
already-constructed dependencies. It performs no filesystem, SQLite, network,
Adapter, process, or Host lifecycle operations.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping

from ai_kiwoom_gateway.runtime.storage_path_policy import (
    StorageTargetPaths,
    StorageTargetState,
    is_validated_storage_target,
)


class OpenApiFuturesConfigError(ValueError):
    """Raised when an immutable operational config snapshot is invalid."""


class StorageEnvironment(str, Enum):
    SYNTHETIC = "SYNTHETIC"
    VALIDATION = "VALIDATION"
    PRODUCTION = "PRODUCTION"


@dataclass(frozen=True)
class OpenApiFuturesConfigSnapshot:
    """One validated config snapshot; path and dependencies are not resolved here."""

    environment: StorageEnvironment
    storage_target: StorageTargetPaths
    schema_path: str
    schema_version: str
    schema_git_blob_sha: str
    source_identity: str
    collector_id: str
    host_instance_id: str
    release_evidence_id: str
    storage_target_id: str
    config_hash: str
    queue_maxsize: int = 1024
    sequence_range_size: int = 10_000
    realtime_max_events: int | None = None
    execution_enabled: bool = False
    orders_authorized: bool = False
    market_capture_enabled: bool = False
    auto_start: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.environment, StorageEnvironment):
            raise OpenApiFuturesConfigError("environment must be an explicit StorageEnvironment")
        if not is_validated_storage_target(self.storage_target):
            raise OpenApiFuturesConfigError(
                "storage_target must come from validate_storage_target()"
            )
        _required_text(self.schema_path, "schema_path")
        if self.schema_version != "0.2":
            raise OpenApiFuturesConfigError("OpenAPI Futures requires reviewed schema version 0.2")
        if not _is_sha(self.schema_git_blob_sha):
            raise OpenApiFuturesConfigError("schema_git_blob_sha must be a 40-character lowercase Git SHA")
        _validate_source_identity(self.source_identity)
        if self.collector_id != "kiwoom-openapi-windows-futures":
            raise OpenApiFuturesConfigError("collector_id does not match the approved OpenAPI Futures collector")
        _required_text(self.host_instance_id, "host_instance_id")
        _required_text(self.release_evidence_id, "release_evidence_id")
        _required_text(self.storage_target_id, "storage_target_id")
        _required_text(self.config_hash, "config_hash")
        if self.queue_maxsize <= 0:
            raise OpenApiFuturesConfigError("queue_maxsize must be > 0")
        if self.sequence_range_size <= 0:
            raise OpenApiFuturesConfigError("sequence_range_size must be > 0")
        if self.realtime_max_events is not None and self.realtime_max_events <= 0:
            raise OpenApiFuturesConfigError("realtime_max_events must be > 0 when set")
        for field_name in (
            "execution_enabled",
            "orders_authorized",
            "market_capture_enabled",
            "auto_start",
        ):
            if getattr(self, field_name) is not False:
                raise OpenApiFuturesConfigError(f"{field_name} must remain false")
        if self.storage_target.environment != self.environment.value:
            raise OpenApiFuturesConfigError("storage target environment does not match config environment")
        if self.storage_target.state not in {
            StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
            StorageTargetState.EXISTS_REQUIRES_GATE_A,
        }:
            raise OpenApiFuturesConfigError("storage target state is unsupported")
        if self.storage_target.state is StorageTargetState.ABSENT_REQUIRES_ACTIVATION:
            if self.storage_target.database_exists:
                raise OpenApiFuturesConfigError("absent storage target reports an existing database")
        elif not self.storage_target.database_exists:
            raise OpenApiFuturesConfigError("Gate A target must report an existing database")
        import ntpath

        expected_db = ntpath.normcase(ntpath.normpath(
            ntpath.join(self.storage_target.canonical_root, "storage_raw.sqlite3")
        ))
        expected_segments = ntpath.normcase(ntpath.normpath(
            ntpath.join(self.storage_target.canonical_root, "raw_segments")
        ))
        actual_db = ntpath.normcase(ntpath.normpath(self.storage_target.database_path))
        actual_segments = ntpath.normcase(ntpath.normpath(self.storage_target.realtime_root))
        if actual_db != expected_db:
            raise OpenApiFuturesConfigError("database path must be derived from the authorized storage root")
        if actual_segments != expected_segments:
            raise OpenApiFuturesConfigError("realtime root must be derived from the authorized storage root")


@dataclass(frozen=True)
class StorageActivationEvidence:
    """Owner-provided activation record identifiers; not an attestation verifier.

    This pure value object deliberately does not read files, inspect ACLs,
    authenticate signatures, or prove that the referenced evidence is genuine.
    A production activation layer must verify those records independently.
    """

    approval_id: str
    storage_target_id: str
    volume_identity: str
    db_creation_authorization_id: str
    store_factory_capability_id: str

    def __post_init__(self) -> None:
        for field_name in (
            "approval_id",
            "storage_target_id",
            "volume_identity",
            "db_creation_authorization_id",
            "store_factory_capability_id",
        ):
            _required_text(getattr(self, field_name), field_name)


@dataclass(frozen=True)
class ExistingDatabaseOpenEvidence:
    """Owner-provided Gate A evidence for one existing database open.

    Values are references, not attestations. The Ops activation verifier must
    independently verify the referenced approval, DB hash, schema/integrity,
    backup/restore, ACL probe, and service identity before constructing a
    capability. This value object performs no I/O.
    """

    database_open_authorization_id: str
    storage_target_id: str
    volume_identity: str
    store_factory_capability_id: str
    database_sha256: str
    schema_version: str
    schema_git_blob_sha: str
    integrity_evidence_id: str
    backup_restore_evidence_id: str
    acl_write_probe_evidence_id: str
    service_identity: str

    def __post_init__(self) -> None:
        for field_name in (
            "database_open_authorization_id",
            "storage_target_id",
            "volume_identity",
            "store_factory_capability_id",
            "integrity_evidence_id",
            "backup_restore_evidence_id",
            "acl_write_probe_evidence_id",
            "service_identity",
        ):
            _required_text(getattr(self, field_name), field_name)
        if len(self.database_sha256) != 64 or any(
            ch not in "0123456789abcdef" for ch in self.database_sha256
        ):
            raise OpenApiFuturesConfigError("database_sha256 must be lowercase SHA-256 hex")
        if self.schema_version != "0.2":
            raise OpenApiFuturesConfigError("existing Storage DB schema version must be 0.2")
        if not _is_sha(self.schema_git_blob_sha):
            raise OpenApiFuturesConfigError("schema_git_blob_sha must be a 40-character lowercase Git SHA")
        if self.service_identity != r"NT AUTHORITY\LOCAL SERVICE":
            raise OpenApiFuturesConfigError("existing Storage DB capability requires NT AUTHORITY\\LOCAL SERVICE")


@dataclass(frozen=True)
class AuthorizedStoreFactoryCapability:
    """Explicit, immutable hand-off authorizing one Runtime-owned Store Factory.

    The factory is opaque and is never invoked during creation or validation
    of this capability. This value does not prove ACL, signature, volume, or
    operator approval; those facts must be independently verified upstream.
    """

    capability_id: str
    target: StorageTargetPaths
    target_id: str
    evidence: StorageActivationEvidence | ExistingDatabaseOpenEvidence
    factory: Any

    def __post_init__(self) -> None:
        _required_text(self.capability_id, "capability_id")
        if not isinstance(self.target, StorageTargetPaths):
            raise OpenApiFuturesConfigError("capability target must be StorageTargetPaths")
        _required_text(self.target_id, "target_id")
        if not isinstance(self.evidence, (StorageActivationEvidence, ExistingDatabaseOpenEvidence)):
            raise OpenApiFuturesConfigError("capability evidence is required")
        if self.evidence.store_factory_capability_id != self.capability_id:
            raise OpenApiFuturesConfigError("Store Factory capability ID does not match activation evidence")
        if self.evidence.storage_target_id != self.target_id:
            raise OpenApiFuturesConfigError("activation evidence target ID does not match capability target ID")
        if self.evidence.volume_identity != self.target.volume_identity:
            raise OpenApiFuturesConfigError("activation evidence volume identity does not match target")
        if not is_validated_storage_target(self.target):
            raise OpenApiFuturesConfigError("Store Factory capability requires a policy-validated target")
        if self.target.state is StorageTargetState.ABSENT_REQUIRES_ACTIVATION:
            if not isinstance(self.evidence, StorageActivationEvidence):
                raise OpenApiFuturesConfigError("new DB target requires creation authorization evidence")
            _required_text(self.evidence.approval_id, "approval_id")
            _required_text(self.evidence.db_creation_authorization_id, "db_creation_authorization_id")
            if self.target.database_exists or self.target.realtime_root_exists:
                raise OpenApiFuturesConfigError("Store Factory capability refuses pre-existing DB/segment state")
        elif self.target.state is StorageTargetState.EXISTS_REQUIRES_GATE_A:
            if not isinstance(self.evidence, ExistingDatabaseOpenEvidence):
                raise OpenApiFuturesConfigError("existing DB requires explicit Gate A open evidence")
            if not self.target.database_exists:
                raise OpenApiFuturesConfigError("existing DB evidence requires the DB to exist")
            if self.evidence.storage_target_id != self.target_id:
                raise OpenApiFuturesConfigError("Gate A evidence target does not match capability target")
        else:
            raise OpenApiFuturesConfigError("Store Factory capability target state is unsupported")
        if not callable(self.factory):
            raise OpenApiFuturesConfigError("Store Factory capability must contain a callable factory")


def authorize_storage_activation(
    *,
    config: OpenApiFuturesConfigSnapshot,
    evidence: StorageActivationEvidence,
    store_factory: Any,
) -> AuthorizedStoreFactoryCapability:
    """Create an inert authorization hand-off for a future Runtime instance.

    This function validates identifier/path-state consistency only. It never
    executes the factory and must only be called after an external activation
    verifier has authenticated the owner approval, volume, ACL and release data.
    """
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be an OpenApiFuturesConfigSnapshot")
    if not isinstance(evidence, StorageActivationEvidence):
        raise TypeError("evidence must be a StorageActivationEvidence")
    if evidence.storage_target_id != config.storage_target_id:
        raise OpenApiFuturesConfigError("activation evidence target reference does not match config storage target")
    if evidence.volume_identity != config.storage_target.volume_identity:
        raise OpenApiFuturesConfigError("activation evidence volume identity does not match config target")
    if evidence.store_factory_capability_id.strip() == "":
        raise OpenApiFuturesConfigError("Store Factory capability identifier is required")
    if evidence.db_creation_authorization_id.strip() == "":
        raise OpenApiFuturesConfigError("DB creation authorization identifier is required")
    if config.storage_target.state is not StorageTargetState.ABSENT_REQUIRES_ACTIVATION:
        raise OpenApiFuturesConfigError(
            "new-DB activation refuses existing targets; use explicit Gate A open evidence"
        )
    if not is_validated_storage_target(config.storage_target):
        raise OpenApiFuturesConfigError("activation requires a policy-validated Storage target")
    if config.storage_target.database_exists:
        raise OpenApiFuturesConfigError("activation refuses an existing database")
    if config.storage_target.realtime_root_exists:
        raise OpenApiFuturesConfigError(
            "activation refuses a pre-existing realtime root; provision separately"
        )
    if not callable(store_factory):
        raise OpenApiFuturesConfigError("an explicit Store Factory callable is required")
    return AuthorizedStoreFactoryCapability(
        capability_id=evidence.store_factory_capability_id,
        target=config.storage_target,
        target_id=config.storage_target_id,
        evidence=evidence,
        factory=store_factory,
    )


def authorize_existing_storage_open(
    *,
    config: OpenApiFuturesConfigSnapshot,
    evidence: ExistingDatabaseOpenEvidence,
    store_factory: Any,
) -> AuthorizedStoreFactoryCapability:
    """Create an inert, Gate A-bound capability for one existing DB.

    The caller must verify all referenced evidence independently. The returned
    capability does not start Runtime or invoke the Store Factory.
    """
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be an OpenApiFuturesConfigSnapshot")
    if not isinstance(evidence, ExistingDatabaseOpenEvidence):
        raise TypeError("existing DB open evidence is required")
    target = config.storage_target
    if target.state is not StorageTargetState.EXISTS_REQUIRES_GATE_A or not target.database_exists:
        raise OpenApiFuturesConfigError("existing DB open capability requires a Gate A target")
    if evidence.storage_target_id != config.storage_target_id:
        raise OpenApiFuturesConfigError("Gate A evidence target reference does not match config storage target")
    if evidence.volume_identity != target.volume_identity:
        raise OpenApiFuturesConfigError("Gate A evidence volume identity does not match config target")
    if evidence.schema_version != config.schema_version:
        raise OpenApiFuturesConfigError("Gate A evidence schema version does not match config")
    if evidence.schema_git_blob_sha != config.schema_git_blob_sha:
        raise OpenApiFuturesConfigError("Gate A evidence schema SHA does not match config")
    if not callable(store_factory):
        raise OpenApiFuturesConfigError("an explicit existing-DB Store Factory callable is required")
    return AuthorizedStoreFactoryCapability(
        capability_id=evidence.store_factory_capability_id,
        target=target,
        target_id=config.storage_target_id,
        evidence=evidence,
        factory=store_factory,
    )


def resolve_openapi_futures_config(
    raw_config: Mapping[str, Any],
    *,
    storage_target: StorageTargetPaths,
    schema_path: str,
    schema_git_blob_sha: str,
    source_identity: str,
    release_evidence_id: str,
    storage_target_id: str,
) -> OpenApiFuturesConfigSnapshot:
    """Resolve exactly one already-parsed config snapshot without performing I/O.

    Duplicate keys must be rejected by the parser before this Mapping is
    constructed; use parse_openapi_futures_config_json for JSON text.
    Unknown keys fail closed. Production authorization is represented by
    explicit evidence identifiers, not inferred from a mode flag.
    """
    if not isinstance(raw_config, Mapping):
        raise OpenApiFuturesConfigError("config snapshot must be a mapping")
    allowed = {
        "version",
        "environment",
        "collector_id",
        "host_instance_id",
        "config_hash",
        "queue_maxsize",
        "sequence_range_size",
        "realtime_max_events",
        "execution_enabled",
        "orders_authorized",
        "market_capture_enabled",
        "auto_start",
    }
    unknown = set(raw_config) - allowed
    if unknown:
        raise OpenApiFuturesConfigError(f"unknown configuration fields: {', '.join(sorted(map(str, unknown)))}")
    required = {"version", "environment", "collector_id", "host_instance_id", "config_hash"}
    missing = required - set(raw_config)
    if missing:
        raise OpenApiFuturesConfigError(f"missing configuration fields: {', '.join(sorted(missing))}")
    if raw_config["version"] != "0.1":
        raise OpenApiFuturesConfigError("config version must be explicitly 0.1")
    try:
        environment = StorageEnvironment(raw_config["environment"])
    except (TypeError, ValueError) as exc:
        raise OpenApiFuturesConfigError("environment is unsupported or missing") from exc

    for flag in ("execution_enabled", "orders_authorized", "market_capture_enabled", "auto_start"):
        if flag in raw_config and raw_config[flag] is not False:
            raise OpenApiFuturesConfigError(f"{flag} must remain false")
    for numeric in ("queue_maxsize", "sequence_range_size", "realtime_max_events"):
        if numeric in raw_config and raw_config[numeric] is not None:
            value = raw_config[numeric]
            if isinstance(value, bool) or not isinstance(value, int):
                raise OpenApiFuturesConfigError(f"{numeric} must be an integer")

    return OpenApiFuturesConfigSnapshot(
        environment=environment,
        storage_target=storage_target,
        schema_path=_required_text(schema_path, "schema_path"),
        schema_version="0.2",
        schema_git_blob_sha=_required_text(schema_git_blob_sha, "schema_git_blob_sha"),
        source_identity=_required_text(source_identity, "source_identity"),
        collector_id=_required_text(raw_config["collector_id"], "collector_id"),
        host_instance_id=_required_text(raw_config["host_instance_id"], "host_instance_id"),
        release_evidence_id=_required_text(release_evidence_id, "release_evidence_id"),
        storage_target_id=_required_text(storage_target_id, "storage_target_id"),
        config_hash=_required_text(raw_config["config_hash"], "config_hash"),
        queue_maxsize=raw_config.get("queue_maxsize", 1024),
        sequence_range_size=raw_config.get("sequence_range_size", 10_000),
        realtime_max_events=raw_config.get("realtime_max_events"),
        execution_enabled=raw_config.get("execution_enabled", False),
        orders_authorized=raw_config.get("orders_authorized", False),
        market_capture_enabled=raw_config.get("market_capture_enabled", False),
        auto_start=raw_config.get("auto_start", False),
    )


def parse_openapi_futures_config_json(
    content: str,
    *,
    storage_target: StorageTargetPaths,
    schema_path: str,
    schema_git_blob_sha: str,
    source_identity: str,
    release_evidence_id: str,
    storage_target_id: str,
) -> OpenApiFuturesConfigSnapshot:
    """Parse JSON with duplicate-key detection, then delegate to pure resolver."""
    def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise OpenApiFuturesConfigError(f"duplicate configuration key: {key}")
            result[key] = value
        return result

    try:
        parsed = json.loads(content, object_pairs_hook=pairs_hook)
    except OpenApiFuturesConfigError:
        raise
    except (TypeError, json.JSONDecodeError) as exc:
        raise OpenApiFuturesConfigError("config must be valid JSON") from exc
    if not isinstance(parsed, dict):
        raise OpenApiFuturesConfigError("config JSON root must be an object")
    return resolve_openapi_futures_config(
        parsed,
        storage_target=storage_target,
        schema_path=schema_path,
        schema_git_blob_sha=schema_git_blob_sha,
        source_identity=source_identity,
        release_evidence_id=release_evidence_id,
        storage_target_id=storage_target_id,
    )


def _required_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise OpenApiFuturesConfigError(f"{field_name} must be a non-empty string")
    if value != value.strip():
        raise OpenApiFuturesConfigError(f"{field_name} must not contain surrounding whitespace")
    return value


def _validate_source_identity(value: str) -> None:
    identity = _required_text(value, "source_identity")
    parts = identity.split("/")
    if len(parts) != 2 or any(not part.strip() for part in parts):
        raise OpenApiFuturesConfigError("source_identity must be exact InstallationId/StreamEpochId")


def _is_sha(value: str) -> bool:
    return isinstance(value, str) and len(value) == 40 and all(ch in "0123456789abcdef" for ch in value)
