"""Append-only Paper/Shadow runtime recorder with hash-chain audit.

This module records consumer bundles and external Master decisions only.
It never submits, simulates, or exposes a broker order endpoint.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
from uuid import uuid4


SHADOW_SCHEMA_VERSION = "0.1"
_ALLOWED_MASTERS = {"AI_MARKET_MASTER", "AI_TRADING_MASTER"}
_FORBIDDEN_KEYS = {
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "password",
    "api_key",
    "app_key",
    "app_secret",
    "authorization",
    "cookie",
    "account_number",
    "account_no",
    "acct_no",
}
_MAX_DECISION_BYTES = 131_072


class ShadowRuntimeError(ValueError):
    pass


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def bundle_sha256(bundle: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json_bytes(dict(bundle))).hexdigest()


class ShadowRunRecorder:
    def __init__(
        self,
        *,
        root: Path,
        run_id: str | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._now_fn = now_fn or (lambda: datetime.now(timezone.utc))
        self.run_id = run_id or str(uuid4())
        self.root = Path(root)
        self.run_dir = self.root / self.run_id
        if self.run_dir.exists():
            raise ShadowRuntimeError("shadow run directory already exists")
        self.run_dir.mkdir(parents=True, exist_ok=False)
        self.events_path = self.run_dir / "events.ndjson"
        self.manifest_path = self.run_dir / "manifest.json"
        self.summary_path = self.run_dir / "summary.json"
        self._sequence = 0
        self._previous_hash = "GENESIS"
        self._bundle_hashes: set[str] = set()
        self._bundle_count = 0
        self._decision_count = 0
        self._closed = False
        self._lock = threading.Lock()
        self._write_json(
            self.manifest_path,
            {
                "shadow_schema_version": SHADOW_SCHEMA_VERSION,
                "run_id": self.run_id,
                "mode": "SHADOW",
                "started_at": self._now().isoformat(),
                "events_file": self.events_path.name,
                "read_only": True,
                "execution_enabled": False,
                "execution_attempted": False,
                "broker_order_endpoint_present": False,
                "decision_source": "EXTERNAL_MASTER_ONLY",
            },
        )

    def record_bundle(self, bundle: Mapping[str, Any]) -> dict[str, Any]:
        self._ensure_open()
        payload = dict(bundle)
        _validate_bundle(payload)
        digest = bundle_sha256(payload)
        record = self._append(
            {
                "record_type": "BUNDLE_LOCK",
                "asset": payload["asset"],
                "symbol": payload["symbol"],
                "bundle_generation": payload["generation"],
                "snapshot_generation": payload["snapshot_generation"],
                "readiness_state": payload["readiness"]["state"],
                "bundle_sha256": digest,
                "bundle": payload,
                "execution_enabled": False,
                "execution_attempted": False,
            }
        )
        self._bundle_hashes.add(digest)
        self._bundle_count += 1
        return record

    def record_decision(
        self,
        *,
        master: str,
        input_bundle_sha256: str,
        decision_payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        self._ensure_open()
        if master not in _ALLOWED_MASTERS:
            raise ShadowRuntimeError("unsupported master")
        if input_bundle_sha256 not in self._bundle_hashes:
            raise ShadowRuntimeError(
                "decision must reference a bundle recorded earlier in this run"
            )
        payload = dict(decision_payload)
        _reject_sensitive_keys(payload)
        encoded = canonical_json_bytes(payload)
        if len(encoded) > _MAX_DECISION_BYTES:
            raise ShadowRuntimeError("decision payload exceeds size limit")

        record = self._append(
            {
                "record_type": "MASTER_DECISION",
                "master": master,
                "input_bundle_sha256": input_bundle_sha256,
                "decision_payload": payload,
                "execution_boundary": {
                    "execution_enabled": False,
                    "execution_attempted": False,
                    "broker_order_endpoint_present": False,
                },
            }
        )
        self._decision_count += 1
        return record

    def close(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                if self.summary_path.exists():
                    return json.loads(self.summary_path.read_text(encoding="utf-8"))
                raise ShadowRuntimeError("shadow run is already closed")
            summary = {
                "shadow_schema_version": SHADOW_SCHEMA_VERSION,
                "run_id": self.run_id,
                "status": "CLOSED",
                "closed_at": self._now().isoformat(),
                "record_count": self._sequence,
                "bundle_count": self._bundle_count,
                "decision_count": self._decision_count,
                "final_record_sha256": self._previous_hash,
                "execution_enabled": False,
                "execution_attempt_count": 0,
            }
            self._write_json(self.summary_path, summary)
            self._closed = True
            return summary

    def _append(self, body: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._ensure_open()
            self._sequence += 1
            record = {
                "shadow_schema_version": SHADOW_SCHEMA_VERSION,
                "run_id": self.run_id,
                "record_sequence": self._sequence,
                "recorded_at": self._now().isoformat(),
                "previous_record_sha256": self._previous_hash,
                **body,
            }
            record["record_sha256"] = _record_sha256(record)
            line = canonical_json_bytes(record) + b"\n"
            with self.events_path.open("ab") as handle:
                handle.write(line)
                handle.flush()
                os.fsync(handle.fileno())
            self._previous_hash = record["record_sha256"]
            return dict(record)

    def _ensure_open(self) -> None:
        if self._closed:
            raise ShadowRuntimeError("shadow run is closed")

    def _now(self) -> datetime:
        value = self._now_fn()
        if value.tzinfo is None:
            raise ShadowRuntimeError("shadow runtime clock must be timezone-aware")
        return value.astimezone(timezone.utc)

    @staticmethod
    def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def audit_shadow_run(run_dir: Path) -> dict[str, Any]:
    run_dir = Path(run_dir)
    manifest_path = run_dir / "manifest.json"
    events_path = run_dir / "events.ndjson"
    if not manifest_path.exists() or not events_path.exists():
        raise ShadowRuntimeError("shadow run manifest/events are required")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    run_id = str(manifest.get("run_id", ""))
    if not run_id:
        raise ShadowRuntimeError("manifest run_id missing")
    if manifest.get("execution_enabled") is not False:
        raise ShadowRuntimeError("execution boundary violated in manifest")

    previous_hash = "GENESIS"
    bundle_hashes: set[str] = set()
    bundle_count = 0
    decision_count = 0
    record_count = 0

    for line_number, raw in enumerate(
        events_path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        if not raw.strip():
            continue
        record = json.loads(raw)
        record_count += 1
        if record.get("run_id") != run_id:
            raise ShadowRuntimeError(f"line {line_number}: run_id mismatch")
        if record.get("record_sequence") != record_count:
            raise ShadowRuntimeError(f"line {line_number}: sequence mismatch")
        if record.get("previous_record_sha256") != previous_hash:
            raise ShadowRuntimeError(f"line {line_number}: hash chain mismatch")
        expected_hash = _record_sha256(record)
        if record.get("record_sha256") != expected_hash:
            raise ShadowRuntimeError(f"line {line_number}: record hash mismatch")

        if record.get("record_type") == "BUNDLE_LOCK":
            bundle = record.get("bundle")
            if not isinstance(bundle, Mapping):
                raise ShadowRuntimeError(f"line {line_number}: bundle missing")
            _validate_bundle(bundle)
            digest = bundle_sha256(bundle)
            if digest != record.get("bundle_sha256"):
                raise ShadowRuntimeError(f"line {line_number}: bundle hash mismatch")
            if record.get("execution_enabled") is not False:
                raise ShadowRuntimeError(f"line {line_number}: execution boundary")
            if record.get("execution_attempted") is not False:
                raise ShadowRuntimeError(f"line {line_number}: execution attempt")
            bundle_hashes.add(digest)
            bundle_count += 1
        elif record.get("record_type") == "MASTER_DECISION":
            if record.get("input_bundle_sha256") not in bundle_hashes:
                raise ShadowRuntimeError(
                    f"line {line_number}: decision references unknown/future bundle"
                )
            boundary = record.get("execution_boundary")
            if not isinstance(boundary, Mapping):
                raise ShadowRuntimeError(f"line {line_number}: boundary missing")
            if boundary.get("execution_enabled") is not False:
                raise ShadowRuntimeError(f"line {line_number}: execution enabled")
            if boundary.get("execution_attempted") is not False:
                raise ShadowRuntimeError(f"line {line_number}: execution attempted")
            if boundary.get("broker_order_endpoint_present") is not False:
                raise ShadowRuntimeError(f"line {line_number}: order endpoint present")
            decision_count += 1
        else:
            raise ShadowRuntimeError(f"line {line_number}: unknown record type")

        previous_hash = expected_hash

    return {
        "status": "SHADOW_AUDIT_PASS",
        "run_id": run_id,
        "record_count": record_count,
        "bundle_count": bundle_count,
        "decision_count": decision_count,
        "final_record_sha256": previous_hash,
        "execution_enabled": False,
        "execution_attempt_count": 0,
    }


def _record_sha256(record: Mapping[str, Any]) -> str:
    material = dict(record)
    material.pop("record_sha256", None)
    return hashlib.sha256(canonical_json_bytes(material)).hexdigest()


def _validate_bundle(bundle: Mapping[str, Any]) -> None:
    if bundle.get("bundle_schema_version") != "0.1":
        raise ShadowRuntimeError("unsupported consumer bundle schema")
    if bundle.get("asset") not in {"stock", "futures", "market", "sector"}:
        raise ShadowRuntimeError("unsupported bundle asset")
    if not isinstance(bundle.get("symbol"), str) or not bundle.get("symbol"):
        raise ShadowRuntimeError("bundle symbol is required")
    if not isinstance(bundle.get("generation"), int):
        raise ShadowRuntimeError("bundle generation is required")
    if not isinstance(bundle.get("snapshot_generation"), int):
        raise ShadowRuntimeError("bundle snapshot_generation is required")
    readiness = bundle.get("readiness")
    if not isinstance(readiness, Mapping):
        raise ShadowRuntimeError("bundle readiness is required")
    if readiness.get("state") not in {"READY", "DEGRADED", "HOLD"}:
        raise ShadowRuntimeError("invalid readiness state")
    constraints = bundle.get("constraints")
    if not isinstance(constraints, Mapping):
        raise ShadowRuntimeError("bundle constraints are required")
    if constraints.get("read_only") is not True:
        raise ShadowRuntimeError("bundle must be read-only")
    if constraints.get("execution_enabled") is not False:
        raise ShadowRuntimeError("bundle execution must be disabled")
    if constraints.get("broker_native_fields_exposed") is not False:
        raise ShadowRuntimeError("broker-native fields must not be exposed")
    if constraints.get("raw_market_stream_exposed") is not False:
        raise ShadowRuntimeError("raw market stream must not be exposed")


def _reject_sensitive_keys(value: Any, path: str = "decision_payload") -> None:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            normalized = str(key).strip().lower().replace("-", "_")
            if normalized in _FORBIDDEN_KEYS:
                raise ShadowRuntimeError(f"sensitive key not allowed: {path}.{key}")
            _reject_sensitive_keys(nested, f"{path}.{key}")
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            _reject_sensitive_keys(nested, f"{path}[{index}]")
