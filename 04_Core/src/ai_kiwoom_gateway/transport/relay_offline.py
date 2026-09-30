from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

PRIVACY_FALSE = (
    "secret_values_included",
    "credential_presence_included",
    "account_identifiers_included",
    "process_ids_included",
    "local_paths_included",
    "machine_identifier_included",
    "raw_market_payload_included",
)

@dataclass(frozen=True)
class RelayAudit:
    timestamp_utc: str
    verdict: str
    byte_count: int
    sha256: str
    reason_code: str

class OfflineRelayStore:
    def __init__(self, ttl_sec: int = 300, max_retries: int = 2) -> None:
        if ttl_sec <= 0 or max_retries < 0:
            raise ValueError("invalid relay bounds")
        self.ttl_sec = ttl_sec
        self.max_retries = max_retries
        self.latest: dict[str, Any] | None = None
        self.latest_sha256: str | None = None
        self.stored_at_epoch: float | None = None
        self.available = True
        self.audits: list[RelayAudit] = []

    @staticmethod
    def _canonical(payload: dict[str, Any]) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    @staticmethod
    def _parse_utc(value: str) -> float:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("generated_at_utc must be timezone-aware")
        return dt.timestamp()

    @classmethod
    def validate_payload(cls, payload: dict[str, Any], now_epoch: float, max_age_sec: int = 300) -> tuple[bytes, str]:
        if payload.get("remote_safe") is not True:
            raise ValueError("REMOTE_SAFE_REQUIRED")
        if payload.get("transport_configured") is not False or payload.get("external_listener_enabled") is not False:
            raise ValueError("TRANSPORT_BOUNDARY_VIOLATION")
        if payload.get("mode") != "READ_ONLY":
            raise ValueError("READ_ONLY_REQUIRED")
        privacy = payload.get("privacy")
        if not isinstance(privacy, dict):
            raise ValueError("PRIVACY_BLOCK_REQUIRED")
        for key in PRIVACY_FALSE:
            if privacy.get(key) is not False:
                raise ValueError(f"FORBIDDEN_PRIVACY_FLAG:{key}")
        policy = payload.get("policy")
        if not isinstance(policy, dict) or policy.get("execution_enabled") is not False or policy.get("orders_authorized") is not False:
            raise ValueError("EXECUTION_ORDER_BLOCK_REQUIRED")
        generated = payload.get("generated_at_utc")
        if not isinstance(generated, str):
            raise ValueError("GENERATED_AT_REQUIRED")
        age = now_epoch - cls._parse_utc(generated)
        if age < -5 or age > max_age_sec:
            raise ValueError("STALE_OR_FUTURE_PAYLOAD")
        body = cls._canonical(payload)
        return body, hashlib.sha256(body).hexdigest()

    def _audit(self, now_epoch: float, verdict: str, body: bytes, sha256: str, reason: str) -> RelayAudit:
        audit = RelayAudit(datetime.fromtimestamp(now_epoch, tz=timezone.utc).isoformat(), verdict, len(body), sha256, reason)
        self.audits.append(audit)
        return audit

    def publish(self, payload: dict[str, Any], now_epoch: float, max_age_sec: int = 300) -> RelayAudit:
        body, sha = self.validate_payload(payload, now_epoch, max_age_sec)
        if not self.available:
            return self._audit(now_epoch, "SKIPPED", body, sha, "RELAY_UNAVAILABLE")
        if self.latest_sha256 == sha:
            return self._audit(now_epoch, "NOOP", body, sha, "DUPLICATE")
        self.latest = json.loads(body.decode("utf-8"))
        self.latest_sha256 = sha
        self.stored_at_epoch = now_epoch
        return self._audit(now_epoch, "STORED", body, sha, "OK")

    def get_latest(self, now_epoch: float) -> dict[str, Any] | None:
        if self.latest is None or self.stored_at_epoch is None:
            return None
        if now_epoch - self.stored_at_epoch > self.ttl_sec:
            self.latest = None
            self.latest_sha256 = None
            self.stored_at_epoch = None
            return None
        return json.loads(json.dumps(self.latest))

    def publish_with_retry(self, payload: dict[str, Any], now_epoch: float, max_age_sec: int = 300) -> RelayAudit:
        last: RelayAudit | None = None
        for _ in range(self.max_retries + 1):
            last = self.publish(payload, now_epoch, max_age_sec)
            if last.reason_code != "RELAY_UNAVAILABLE":
                return last
        assert last is not None
        return last
