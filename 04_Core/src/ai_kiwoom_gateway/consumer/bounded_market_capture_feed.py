"""Finite, explicitly budgeted persistent read-only market capture feed."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import platform
import sqlite3
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint
from ai_kiwoom_gateway.collectors.rest.ka10051 import build_ka10051_request
from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request
from ai_kiwoom_gateway.collectors.rest.ka90005 import build_ka90005_request
from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse
from ai_kiwoom_gateway.transport.protocol import RestTransport

PRODUCTION_BASE_URL = "https://api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"
ALLOWED_ENDPOINTS = ("ka90005", "ka20001", "ka10051")
SEOUL = ZoneInfo("Asia/Seoul")
REPO_ROOT = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO_ROOT / "04_Core" / "storage" / "schema_v0.1.sql"
FEED_ROOT = (REPO_ROOT / "runtime_data" / "issue22_market_capture_feed").resolve()
RUN_LOCK_PATH = FEED_ROOT / ".issue22_bounded_feed.lock"
RUN_STATE_PATH = FEED_ROOT / ".issue22_bounded_feed_state.json"
HOURLY_COOLDOWN_SECONDS = 3600
SUCCESSFUL_PASS_COOLDOWN_SECONDS = 600
SUCCESSFUL_PASS_COOLDOWN_SECONDS = 600
REQUIRED_COLUMNS = {
    "sequence_allocator": {"name", "next_value"},
    "capture_session": {"session_id", "status", "started_at", "gateway_version"},
    "raw_capture": {
        "capture_id", "store_sequence", "session_id", "source_endpoint",
        "market", "received_at", "payload_raw", "payload_sha256",
        "payload_size_bytes", "request_context_json",
    },
}


class FeedSafetyError(RuntimeError):
    """An explicit local safety gate was not satisfied."""


class BoundedReadOnlyTransport:
    """Whitelist provider routes and count every attempted request before delegation."""

    def __init__(
        self,
        delegate: RestTransport,
        *,
        max_data_requests: int,
        max_token_requests: int,
        base_url: str = PRODUCTION_BASE_URL,
        token_path: str = TOKEN_PATH,
    ) -> None:
        if max_data_requests < 1 or max_token_requests < 1:
            raise ValueError("request budgets must be positive")
        self._delegate = delegate
        self._host = urlsplit(base_url).netloc.lower()
        self._token_path = token_path
        self._market_paths = {get_endpoint(name).http_path for name in ALLOWED_ENDPOINTS}
        if None in self._market_paths:
            raise FeedSafetyError("approved market endpoint has no HTTP path")
        self.max_data_requests = max_data_requests
        self.max_token_requests = max_token_requests
        self.data_requests = 0
        self.token_requests = 0

    async def request(self, request: TransportRequest) -> TransportResponse:
        parsed = urlsplit(request.url)
        if parsed.scheme.lower() != "https" or parsed.netloc.lower() != self._host:
            raise FeedSafetyError("BLOCKED_NON_APPROVED_OR_NON_TLS_HOST")
        if request.method.upper() != "POST":
            raise FeedSafetyError("BLOCKED_NON_POST_REQUEST")
        if parsed.path == self._token_path:
            if self.token_requests >= self.max_token_requests:
                raise FeedSafetyError("TOKEN_REQUEST_BUDGET_EXHAUSTED")
            self.token_requests += 1
        elif parsed.path in self._market_paths:
            if self.data_requests >= self.max_data_requests:
                raise FeedSafetyError("DATA_REQUEST_BUDGET_EXHAUSTED")
            self.data_requests += 1
        else:
            raise FeedSafetyError("BLOCKED_NON_MARKET_ENDPOINT")
        response = await self._delegate.request(request)
        # Fail closed on HTTP errors (including 429); no retry/backoff in this finite
        # runner. The attempted request has already consumed the relevant budget.
        if response.http_status < 200 or response.http_status >= 300:
            raise FeedSafetyError(f"HTTP_STATUS_{response.http_status}_STOP")
        return response

    async def aclose(self) -> None:
        await self._delegate.aclose()


def validate_limits(
    *,
    max_passes: int,
    interval_sec: int,
    max_data_requests_per_hour: int,
    max_token_requests_total: int,
    max_runtime_sec: int,
    max_capture_age_sec: int = 300,
) -> None:
    if not 1 <= max_passes <= 24:
        raise FeedSafetyError("max_passes must be between 1 and 24")
    if not 1 <= interval_sec <= 86_400:
        raise FeedSafetyError("interval_sec must be between 1 and 86400 seconds")
    if max_data_requests_per_hour < 6:
        raise FeedSafetyError("max_data_requests_per_hour must be >= 6")
    if max_passes * 6 > max_data_requests_per_hour:
        raise FeedSafetyError("pass count exceeds declared hourly data-request budget")
    if max_passes > 1:
        minimum_interval = math.floor(21_600 / max_data_requests_per_hour) + 1
        if interval_sec < minimum_interval:
            raise FeedSafetyError(
                "interval_sec is too short for the declared hourly request budget; "
                f"minimum is {minimum_interval} seconds"
            )
    if not 1 <= max_token_requests_total <= 24:
        raise FeedSafetyError("max_token_requests_total must be between 1 and 24")
    if not 1 <= max_runtime_sec <= 86_400:
        raise FeedSafetyError("max_runtime_sec must be between 1 and 86400 seconds")
    if not 1 <= max_capture_age_sec <= 300:
        raise FeedSafetyError("max_capture_age_sec must be between 1 and 300 seconds")
    if max_runtime_sec <= (max_passes - 1) * interval_sec:
        raise FeedSafetyError("max_runtime_sec cannot accommodate the requested schedule")


def safe_db_path(raw_path: str) -> Path:
    path = Path(raw_path).expanduser().resolve()
    try:
        path.relative_to(FEED_ROOT)
    except ValueError as exc:
        raise FeedSafetyError("DB must be under the dedicated issue22_market_capture_feed directory") from exc
    if path == FEED_ROOT or path.suffix.lower() not in {".sqlite3", ".db"}:
        raise FeedSafetyError("DB path must identify a .sqlite3 or .db file")
    return path


def acquire_run_lock(run_id: str, lock_path: Path = RUN_LOCK_PATH) -> None:
    """Create an exclusive lock; stale locks deliberately require human review."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise FeedSafetyError("FEED_LOCK_EXISTS_ACTIVE_OR_STALE; manual review required") from exc
    try:
        payload = json.dumps({
            "run_id": run_id,
            "pid": os.getpid(),
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }).encode("utf-8")
        os.write(descriptor, payload)
    finally:
        os.close(descriptor)


def release_run_lock(run_id: str, lock_path: Path = RUN_LOCK_PATH) -> None:
    """Remove only the lock created by this run; never clear another run's lock."""
    if not lock_path.exists():
        return
    try:
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise FeedSafetyError("FEED_LOCK_INVALID; manual review required")
    if lock_data.get("run_id") != run_id:
        raise FeedSafetyError("FEED_LOCK_OWNERSHIP_MISMATCH; lock preserved")
    lock_path.unlink()


def enforce_hourly_cooldown(
    state_path: Path = RUN_STATE_PATH,
    *,
    now_utc: datetime | None = None,
    manifest_dir: Path = FEED_ROOT,
    lock_path: Path = RUN_LOCK_PATH,
) -> int:
    """Use a 10-minute cooldown only after a verified clean producer PASS; otherwise 60 minutes."""
    if lock_path.exists():
        raise FeedSafetyError("FEED_LOCK_EXISTS_ACTIVE_OR_STALE; manual review required")
    if not state_path.exists():
        return HOURLY_COOLDOWN_SECONDS
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        finished_raw = state["finished_at_utc"]
        finished = datetime.fromisoformat(str(finished_raw))
        if finished.tzinfo is None or finished.utcoffset() is None:
            raise ValueError("finish timestamp must be timezone-aware")
        now = now_utc or datetime.now(timezone.utc)
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("current timestamp must be timezone-aware")
        elapsed = (now.astimezone(timezone.utc) - finished.astimezone(timezone.utc)).total_seconds()
        saved_status = str(state.get("status", ""))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise FeedSafetyError("FEED_RUN_STATE_INVALID; manual review required") from exc
    if saved_status == "FINALIZATION_PENDING":
        raise FeedSafetyError("FEED_FINALIZATION_INCOMPLETE; manual review required")

    cooldown_seconds = HOURLY_COOLDOWN_SECONDS
    if saved_status == "BOUNDED_FEED_PASS":
        # A PASS run-state by itself is insufficient; corroborate the unique final manifest.
        matches: list[dict[str, object]] = []
        try:
            for path in manifest_dir.glob("issue22-feed-*-manifest.json"):
                candidate = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(candidate, dict) and candidate.get("run_id") == state.get("run_id"):
                    matches.append(candidate)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FeedSafetyError("FEED_MANIFEST_INVALID; manual review required") from exc
        if len(matches) != 1:
            raise FeedSafetyError("FEED_MANIFEST_NOT_UNIQUE; manual review required")
        manifest = matches[0]
        passes = manifest.get("passes")
        captures = (
            passes[0].get("captures")
            if isinstance(passes, list) and len(passes) == 1 and isinstance(passes[0], dict)
            else None
        )
        expected_pairs = {
            "KOSPI|ka90005", "KOSPI|ka20001", "KOSPI|ka10051",
            "KOSDAQ|ka90005", "KOSDAQ|ka20001", "KOSDAQ|ka10051",
        }
        observed_pairs = {
            f"{row.get('market')}|{row.get('endpoint')}"
            for row in captures if isinstance(row, dict)
        } if isinstance(captures, list) else set()
        captures_ok = (
            isinstance(captures, list) and len(captures) == 6
            and observed_pairs == expected_pairs
            and all(
                isinstance(row, dict) and row.get("status") == "PERSISTED"
                and row.get("return_code") == 0 for row in captures
            )
        )
        manifest_ok = (
            manifest.get("status") == "BOUNDED_FEED_PASS"
            and manifest.get("run_id") == state.get("run_id")
            and manifest.get("data_requests") == 6
            and isinstance(manifest.get("token_requests"), int)
            and 0 <= manifest.get("token_requests") <= 1
            and manifest.get("completed_passes") == 1
            and manifest.get("cleanup_errors") == []
            and manifest.get("finalization_errors") == []
            and state.get("data_requests") == 6
            and isinstance(state.get("token_requests"), int)
            and 0 <= state.get("token_requests") <= 1
            and captures_ok
        )
        if not manifest_ok:
            raise FeedSafetyError("FEED_PASS_EVIDENCE_INCOMPLETE; retain 60-minute cooldown")
        cooldown_seconds = SUCCESSFUL_PASS_COOLDOWN_SECONDS

    remaining = max(0, math.ceil(cooldown_seconds - elapsed))
    if remaining > 0:
        if cooldown_seconds == SUCCESSFUL_PASS_COOLDOWN_SECONDS:
            raise FeedSafetyError(f"FEED_SUCCESS_COOLDOWN_ACTIVE:{remaining}_SECONDS_REMAINING")
        raise FeedSafetyError(f"FEED_HOURLY_COOLDOWN_ACTIVE:{remaining}_SECONDS_REMAINING")
    return cooldown_seconds



def persist_run_state(
    *,
    state_path: Path = RUN_STATE_PATH,
    run_id: str,
    finished_at: datetime,
    status: str,
    data_requests: int,
    token_requests: int,
) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": "0.1",
        "run_id": run_id,
        "finished_at_utc": finished_at.astimezone(timezone.utc).isoformat(),
        "status": status,
        "data_requests": data_requests,
        "token_requests": token_requests,
        "raw_payloads_or_credentials_saved": False,
    }
    temporary = state_path.with_name(state_path.name + "." + uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(state_path)


def validate_existing_schema(db_path: Path) -> None:
    """Validate an existing feed DB through a read-only connection only."""
    uri = db_path.as_uri() + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=2.0)
        try:
            connection.execute("PRAGMA query_only=ON")
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            missing = set(REQUIRED_COLUMNS) - tables
            if missing:
                raise FeedSafetyError("EXISTING_DB_MISSING_TABLES:" + ",".join(sorted(missing)))
            for table, required in REQUIRED_COLUMNS.items():
                columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
                if not required.issubset(columns):
                    raise FeedSafetyError("EXISTING_DB_SCHEMA_MISMATCH:" + table)
            version = connection.execute(
                "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
            ).fetchone()
            if version is None or str(version[0]) != "0.1":
                raise FeedSafetyError("EXISTING_DB_SCHEMA_VERSION_MISMATCH")
            allocator = connection.execute(
                "SELECT next_value FROM sequence_allocator WHERE name='store_sequence'"
            ).fetchone()
            if allocator is None or int(allocator[0]) < 1:
                raise FeedSafetyError("EXISTING_DB_ALLOCATOR_INVALID")
            journal_mode = connection.execute("PRAGMA journal_mode").fetchone()
            if journal_mode is None or str(journal_mode[0]).lower() != "wal":
                raise FeedSafetyError("EXISTING_DB_JOURNAL_MODE_NOT_WAL")
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise FeedSafetyError("EXISTING_DB_READ_ONLY_VALIDATION_FAILED") from exc


def validation_resolver(source_endpoint: str, execution_enabled: bool):
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint not in ALLOWED_ENDPOINTS:
        raise EndpointNotAllowedError("endpoint is outside the three-endpoint allowlist")
    spec = get_endpoint(source_endpoint)
    if not spec.read_only or spec.verification != "SPEC_VERIFIED":
        raise EndpointNotAllowedError("endpoint is not verified read-only")
    return replace(spec, enabled=True)


def requests_for_pass(date_kst: str):
    requests = []
    for market in ("KOSPI", "KOSDAQ"):
        requests.extend([
            (market, build_ka90005_request(
                date=date_kst, market=market, stex_tp="1",
                amt_qty_tp="1", min_tic_tp="1",
                capture_reason="ISSUE22_BOUNDED_PERSISTENT_FEED",
            )),
            (market, build_ka20001_request(
                market=market, capture_reason="ISSUE22_BOUNDED_PERSISTENT_FEED",
            )),
            (market, build_ka10051_request(
                market=market, basis="amount", stex_tp="1",
                capture_reason="ISSUE22_BOUNDED_PERSISTENT_FEED",
            )),
        ])
    return requests


def validate_capture_row(
    row,
    *,
    sequence: int,
    last_sequence: int | None,
    max_capture_age_sec: int,
    now_utc: datetime | None = None,
) -> dict[str, object]:
    """Validate a newly persisted row without logging or exposing its payload."""
    payload_bytes = bytes(row["payload_raw"])
    expected_size = int(row["payload_size_bytes"])
    if len(payload_bytes) != expected_size:
        raise FeedSafetyError("PAYLOAD_SIZE_MISMATCH")
    payload_hash = hashlib.sha256(payload_bytes).hexdigest()
    if payload_hash != str(row["payload_sha256"]):
        raise FeedSafetyError("PAYLOAD_SHA256_MISMATCH")
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FeedSafetyError("INVALID_PAYLOAD_JSON") from exc
    if not isinstance(payload, dict):
        raise FeedSafetyError("INVALID_PAYLOAD_SHAPE")
    try:
        received_at = datetime.fromisoformat(str(row["received_at"]))
        if received_at.tzinfo is None or received_at.utcoffset() is None:
            raise ValueError("received_at must include timezone")
    except (TypeError, ValueError) as exc:
        raise FeedSafetyError("INVALID_RECEIVED_AT") from exc
    now = now_utc or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise FeedSafetyError("VALIDATION_CLOCK_MUST_BE_TIMEZONE_AWARE")
    age_sec = (now.astimezone(timezone.utc) - received_at.astimezone(timezone.utc)).total_seconds()
    if age_sec < -5 or age_sec > max_capture_age_sec:
        raise FeedSafetyError("FRESHNESS_GATE_REJECTED")
    if sequence < 1 or (last_sequence is not None and sequence <= last_sequence):
        raise FeedSafetyError("NON_MONOTONIC_STORE_SEQUENCE")
    try:
        return_code = int(payload["return_code"])
    except (KeyError, TypeError, ValueError) as exc:
        raise FeedSafetyError("PROVIDER_RETURN_CODE_NONZERO_OR_INVALID") from exc
    if return_code != 0:
        raise FeedSafetyError("PROVIDER_RETURN_CODE_NONZERO_OR_INVALID")
    return {
        "return_code": return_code,
        "received_at": str(row["received_at"]),
        "age_sec": round(age_sec, 3),
        "payload_sha256": payload_hash,
        "payload_size_bytes": expected_size,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Finite opt-in read-only market feed producer")
    parser.add_argument("--db", required=True, help="Path under runtime_data/issue22_market_capture_feed")
    parser.add_argument("--max-passes", required=True, type=int)
    parser.add_argument("--interval-sec", required=True, type=int)
    parser.add_argument("--max-data-requests-per-hour", required=True, type=int)
    parser.add_argument("--max-token-requests-total", required=True, type=int)
    parser.add_argument("--max-runtime-sec", required=True, type=int)
    parser.add_argument("--max-capture-age-sec", type=int, default=300)
    parser.add_argument("--ack-read-only-production", action="store_true")
    return parser


def _write_json_atomically(path: Path, payload: dict[str, object]) -> None:
    """Atomically replace a JSON artifact so failed writes never expose partial JSON."""
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        try:
            if temporary.exists():
                temporary.unlink()
        except OSError:
            # Preserve the original write/replace exception; orphan temp files are
            # non-authoritative and never treated as final manifests.
            pass


def finalize_feed_run(
    *,
    manifest_path: Path,
    manifest: dict[str, object],
    run_id: str,
    finished_at: datetime,
    target_status: str,
    target_error_code: str | None,
    data_requests: int,
    token_requests: int,
    lock_owned: bool,
    state_path: Path = RUN_STATE_PATH,
    lock_path: Path = RUN_LOCK_PATH,
    manifest_writer=None,
    state_writer=None,
    lock_releaser=None,
) -> tuple[str, str | None, int]:
    """Finalize feed artifacts fail-closed; a run state cannot PASS before its manifest.

    The order deliberately commits non-PASS FINALIZATION_PENDING markers first.
    The lock remains held until both pending artifacts exist. After lock release,
    the pending cooldown record blocks a competing run while final artifacts commit.
    A PASS run-state is only persisted after the final PASS manifest is atomically
    written. Any later failure is converted to ABORTED, with best-effort rewrite of
    both artifacts. An unresolved finalization failure never writes a PASS state.
    """
    manifest_writer = manifest_writer or _write_json_atomically
    state_writer = state_writer or persist_run_state
    lock_releaser = lock_releaser or release_run_lock
    final_status = target_status
    final_error = target_error_code
    final_exit = 0 if target_status == "BOUNDED_FEED_PASS" else 2
    manifest.setdefault("finalization_errors", [])

    def write_manifest(status_value: str, error_value: str | None) -> None:
        manifest["status"] = status_value
        manifest["error_code"] = error_value
        manifest_writer(manifest_path, manifest)

    def save_state(status_value: str) -> None:
        state_writer(
            state_path=state_path,
            run_id=run_id,
            finished_at=finished_at,
            status=status_value,
            data_requests=data_requests,
            token_requests=token_requests,
        )

    def abort(reason: str) -> None:
        nonlocal final_status, final_error, final_exit
        final_status = "BOUNDED_FEED_ABORTED"
        if final_error is None:
            final_error = reason
        if reason not in manifest["finalization_errors"]:
            manifest["finalization_errors"].append(reason)
        final_exit = 2

    def best_effort_write_abort() -> None:
        try:
            write_manifest(final_status, final_error)
        except Exception:
            pass

    def best_effort_save_abort() -> None:
        try:
            save_state(final_status)
        except Exception:
            pass

    # Stage 1: create a durable, non-PASS manifest before any run-state can say PASS.
    try:
        write_manifest("FINALIZATION_PENDING", final_error)
    except Exception:
        abort("MANIFEST_WRITE_FAILED")
        best_effort_save_abort()
        best_effort_write_abort()
        # Retain our lock: neither final artifact was confirmed at the first gate.
        return final_status, final_error, final_exit

    # Stage 2: establish a cooldown gate while this run still owns the lock.
    try:
        save_state("FINALIZATION_PENDING")
    except Exception:
        abort("RUN_STATE_WRITE_FAILED")
        best_effort_write_abort()
        best_effort_save_abort()
        # Retain lock for manual review. Never record PASS on this branch.
        return final_status, final_error, final_exit

    # Stage 3: release only our own lock. Pending state already blocks a new run.
    if lock_owned:
        try:
            lock_releaser(run_id, lock_path)
        except Exception:
            abort("RUN_LOCK_RELEASE_FAILED")
            best_effort_write_abort()
            best_effort_save_abort()
            return final_status, final_error, final_exit

    # Stage 4: final manifest first, then final run state. Any failure is non-PASS.
    try:
        write_manifest(final_status, final_error)
    except Exception:
        abort("MANIFEST_WRITE_FAILED")
        best_effort_write_abort()
        best_effort_save_abort()
        return final_status, final_error, final_exit

    try:
        save_state(final_status)
    except Exception:
        abort("RUN_STATE_WRITE_FAILED")
        best_effort_write_abort()
        best_effort_save_abort()
        return final_status, final_error, final_exit

    return final_status, final_error, final_exit


async def run_feed(args: argparse.Namespace) -> int:
    if not args.ack_read_only_production:
        raise FeedSafetyError("EXPLICIT_READ_ONLY_PRODUCTION_ACK_REQUIRED")
    validate_limits(
        max_passes=args.max_passes,
        interval_sec=args.interval_sec,
        max_data_requests_per_hour=args.max_data_requests_per_hour,
        max_token_requests_total=args.max_token_requests_total,
        max_runtime_sec=args.max_runtime_sec,
        max_capture_age_sec=args.max_capture_age_sec,
    )
    db_path = safe_db_path(args.db)
    run_id = "issue22-feed-" + str(uuid4())
    lock_owned = False
    try:
        acquire_run_lock(run_id)
        lock_owned = True
        enforce_hourly_cooldown()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        new_db = not db_path.exists()
        if new_db:
            store = SQLiteStore.open(db_path)
            store.initialize_schema(SCHEMA_PATH)
        else:
            validate_existing_schema(db_path)
            store = SQLiteStore.open(db_path)
    except BaseException:
        if lock_owned:
            release_run_lock(run_id)
        raise

    session_id = run_id + "-session"
    manifest_path = db_path.parent / (run_id + "-manifest.json")
    started = datetime.now(timezone.utc)
    started_clock = time.monotonic()
    deadline = started_clock + args.max_runtime_sec
    transport = None
    writer = None
    session_created = False
    finalized = False
    rows: list[dict[str, object]] = []
    last_sequence_this_run: int | None = None
    status = "BOUNDED_FEED_ABORTED"
    error_code: str | None = None
    exit_code = 2

    try:
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="issue22-bounded-persistent-feed-v0.1",
            host_instance_id=platform.node() or "unknown-host",
            started_at=started,
        )
        session_created = True
        transport = BoundedReadOnlyTransport(
            HttpxRestTransport(),
            max_data_requests=args.max_data_requests_per_hour,
            max_token_requests=args.max_token_requests_total,
        )
        issuer = KiwoomTokenIssuer(
            base_url=PRODUCTION_BASE_URL,
            token_path=TOKEN_PATH,
            transport=transport,
            secrets=EnvironmentSecretProvider(
                app_key_env="KIWOOM_APP_KEY",
                app_secret_env="KIWOOM_APP_SECRET",
            ),
            timeout_sec=10,
        )
        token_manager = TokenManager(issuer, refresh_safety_margin_sec=300)
        allocator = StoreSequenceAllocator(store.connection, range_size=100)
        writer = StorageWriter(store, allocator)
        await writer.start()
        collector = BaseRestCollector(
            base_url=PRODUCTION_BASE_URL,
            collector_id="issue22-bounded-persistent-market-feed",
            session_id=session_id,
            timeout_sec=10,
            token_manager=token_manager,
            transport=transport,
            storage_writer=writer,
            endpoint_resolver=validation_resolver,
            execution_enabled=False,
        )

        for pass_index in range(args.max_passes):
            if time.monotonic() >= deadline:
                error_code = "MAX_RUNTIME_REACHED"
                break
            if pass_index:
                if time.monotonic() + args.interval_sec >= deadline:
                    error_code = "MAX_RUNTIME_TOO_SHORT_FOR_NEXT_PASS"
                    break
                await asyncio.sleep(args.interval_sec)
                if time.monotonic() >= deadline:
                    error_code = "MAX_RUNTIME_REACHED_AFTER_WAIT"
                    break

            pass_result: dict[str, object] = {
                "pass_index": pass_index + 1,
                "started_at_utc": datetime.now(timezone.utc).isoformat(),
                "status": "INCOMPLETE",
                "captures": [],
            }
            captures: list[dict[str, object]] = []
            for market, request in requests_for_pass(datetime.now(SEOUL).strftime("%Y%m%d")):
                remaining_sec = deadline - time.monotonic()
                if remaining_sec <= 0:
                    error_code = "MAX_RUNTIME_REACHED_BEFORE_REQUEST"
                    captures.append({
                        "market": market,
                        "endpoint": request.source_endpoint,
                        "status": "REQUEST_SKIPPED",
                        "reason_code": error_code,
                    })
                    break
                try:
                    async with asyncio.timeout(remaining_sec):
                        ack = await collector.collect(request)
                except Exception as exc:
                    error_code = (
                        "MAX_RUNTIME_REACHED_DURING_REQUEST"
                        if isinstance(exc, TimeoutError)
                        else str(exc) if isinstance(exc, FeedSafetyError)
                        else type(exc).__name__
                    )
                    captures.append({
                        "market": market,
                        "endpoint": request.source_endpoint,
                        "status": "REQUEST_FAILED",
                        "reason_code": error_code,
                    })
                    break
                item: dict[str, object] = {
                    "market": market,
                    "endpoint": request.source_endpoint,
                    "status": ack.status,
                    "store_sequence": ack.store_sequence,
                }
                if ack.status != "PERSISTED":
                    item["reason_code"] = ack.error_code or "NOT_PERSISTED"
                    captures.append(item)
                    error_code = str(item["reason_code"])
                    break
                row = store.fetch_raw_capture(ack.capture_id)
                if row is None:
                    item["reason_code"] = "PERSISTED_ROW_NOT_READABLE"
                    captures.append(item)
                    error_code = str(item["reason_code"])
                    break
                sequence = int(ack.store_sequence)
                try:
                    evidence = validate_capture_row(
                        row,
                        sequence=sequence,
                        last_sequence=last_sequence_this_run,
                        max_capture_age_sec=args.max_capture_age_sec,
                        now_utc=datetime.now(timezone.utc),
                    )
                except FeedSafetyError as exc:
                    item["reason_code"] = str(exc)
                    captures.append(item)
                    error_code = str(exc)
                    break
                last_sequence_this_run = sequence
                item.update(evidence)
                captures.append(item)

            pass_result["captures"] = captures
            pass_result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
            if len(captures) == 6 and all(
                item.get("status") == "PERSISTED" and item.get("return_code") == 0
                for item in captures
            ):
                pass_result["status"] = "PASS"
            rows.append(pass_result)
            if pass_result["status"] != "PASS":
                break

        complete = (
            len(rows) == args.max_passes
            and all(item["status"] == "PASS" for item in rows)
            and error_code is None
            and transport.data_requests == args.max_passes * 6
        )
        status = "BOUNDED_FEED_PASS" if complete else "BOUNDED_FEED_INCOMPLETE"
        if not complete and error_code is None:
            error_code = "NOT_ALL_REQUESTED_PASSES_COMPLETED"
        store.finish_session(
            session_id=session_id,
            status="CLOSED",
            notes=status + "; error_code=" + (error_code or "NONE"),
        )
        finalized = True
        exit_code = 0 if complete else 2
    except BaseException as exc:
        status = "BOUNDED_FEED_ABORTED"
        error_code = str(exc) if isinstance(exc, FeedSafetyError) else type(exc).__name__
        if session_created and not finalized:
            try:
                store.finish_session(
                    session_id=session_id,
                    status="CRASHED",
                    notes=status + "; error_code=" + error_code,
                )
                finalized = True
            except Exception:
                pass
        raise
    finally:
        # Close resources first; finalization below is a dedicated fail-closed
        # protocol that prevents a persisted PASS if manifest creation fails.
        cleanup_errors: list[str] = []
        if writer is not None:
            try:
                await writer.stop()
            except Exception:
                cleanup_errors.append("WRITER_STOP_FAILED")
        if transport is not None:
            try:
                await transport.aclose()
            except Exception:
                cleanup_errors.append("TRANSPORT_CLOSE_FAILED")
        try:
            store.close()
        except Exception:
            cleanup_errors.append("STORE_CLOSE_FAILED")
        if cleanup_errors:
            status = "BOUNDED_FEED_ABORTED"
            error_code = error_code or cleanup_errors[0]
            exit_code = 2

        finished_at = datetime.now(timezone.utc)
        manifest = {
            "schema_version": "0.1",
            "run_id": run_id,
            "session_id": session_id,
            "started_at_utc": started.isoformat(),
            "finished_at_utc": finished_at.isoformat(),
            "duration_sec": round(time.monotonic() - started_clock, 3),
            "database": str(db_path),
            "database_created_by_this_run": new_db,
            "status": status,
            "error_code": error_code,
            "cleanup_errors": cleanup_errors,
            "finalization_errors": [],
            "configured_max_passes": args.max_passes,
            "completed_passes": len(rows),
            "interval_sec": args.interval_sec,
            "max_runtime_sec": args.max_runtime_sec,
            "max_capture_age_sec": args.max_capture_age_sec,
            "max_data_requests_per_hour": args.max_data_requests_per_hour,
            "data_requests": transport.data_requests if transport is not None else 0,
            "max_token_requests_total": args.max_token_requests_total,
            "token_requests": transport.token_requests if transport is not None else 0,
            "read_only": True,
            "execution_enabled": False,
            "orders_authorized": False,
            "consumer_or_adapter_touched": False,
            "ops_config_changed": False,
            "github_actions_used": False,
            "passes": rows,
        }
        status, error_code, exit_code = finalize_feed_run(
            manifest_path=manifest_path,
            manifest=manifest,
            run_id=run_id,
            finished_at=finished_at,
            target_status=status,
            target_error_code=error_code,
            data_requests=transport.data_requests if transport is not None else 0,
            token_requests=transport.token_requests if transport is not None else 0,
            lock_owned=lock_owned,
        )
        print(json.dumps(manifest, ensure_ascii=False, indent=2))

    return exit_code


def main() -> int:
    args = build_parser().parse_args()
    try:
        return asyncio.run(run_feed(args))
    except FeedSafetyError as exc:
        print(json.dumps({
            "status": "BLOCKED_BY_SAFETY_GATE",
            "reason_code": str(exc),
            "production_requests_made": False,
        }, ensure_ascii=False))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
