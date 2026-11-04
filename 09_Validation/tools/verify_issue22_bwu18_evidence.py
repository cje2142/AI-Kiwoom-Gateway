"""Offline BWU-18 verifier for one approved, run-scoped Issue #22 capture.

This tool never calls the network or mutates the SQLite database. It checks the
manifest/raw-row lineage, payload integrity, request market mapping, timestamp
provenance and the current per-endpoint normalizer contract. Receipt time is
never substituted for source time.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import quote
from zoneinfo import ZoneInfo

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CORE_SRC = _REPO_ROOT / "04_Core" / "src"
if str(_CORE_SRC) not in sys.path:
    sys.path.insert(0, str(_CORE_SRC))

from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture

VERIFIER_VERSION = "bwu18-0.1.0"
EXPECTED_HARNESS_HEAD = "970672f78e880e51c73372f63deeb5e422b6446f"
EXPECTED_BASE_HEAD = "83c9c7f97f02aebcf8805272fe3d0b09189aebe0"
APPROVED_RUN_PROFILES = {
    "issue22-comment-6566023059": {
        "capture_date_kst": "20261102",
        "approved_window_start": "2026-11-02T10:00:00+09:00",
        "approved_window_end": "2026-11-02T10:10:00+09:00",
        "capture_branch": "tooling/issue22-bwu17-window-0930-1100-20261102",
    },
    "issue22-comment-6619865816": {
        "capture_date_kst": "20261104",
        "approved_window_start": "2026-11-04T10:15:00+09:00",
        "approved_window_end": "2026-11-04T10:25:00+09:00",
        "capture_branch": "tooling/issue22-bwu17-window-0930-1100-20261102",
    },
}
CLOCK_SKEW_TOLERANCE_SECONDS = 2
MAX_SOURCE_AGE_SECONDS = 300
SEOUL = ZoneInfo("Asia/Seoul")

EXPECTED_PAIRS = {
    (market, endpoint)
    for market in ("KOSPI", "KOSDAQ")
    for endpoint in ("ka90005", "ka20001", "ka10051")
}
SENSITIVE_KEY_PARTS = (
    "authorization", "token", "secret", "appkey", "app_key",
    "password", "account_no", "account_number",
)


class VerificationError(ValueError):
    """Raised when evidence integrity or a mandatory verifier precondition fails."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise VerificationError(message)


def _json_object(value: Any, label: str) -> dict[str, Any]:
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = bytes(value).decode("utf-8")
    if isinstance(value, str):
        value = json.loads(value)
    _require(isinstance(value, dict), f"{label}_MUST_BE_OBJECT")
    return value


def _aware_datetime(value: Any, label: str) -> datetime:
    _require(isinstance(value, str) and bool(value.strip()), f"{label}_MISSING")
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise VerificationError(f"{label}_INVALID_ISO8601") from exc
    _require(parsed.tzinfo is not None and parsed.utcoffset() is not None,
             f"{label}_MUST_INCLUDE_TIMEZONE_OFFSET")
    return parsed


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _positive_int(value: Any, label: str) -> int:
    _require(type(value) is int and value >= 0, f"{label}_MUST_BE_NONNEGATIVE_INTEGER")
    return value


def _market_from_request(endpoint: str, context: Mapping[str, Any]) -> str:
    raw = str(context.get("mrkt_tp", ""))
    if endpoint == "ka90005":
        mapping = {"P00101": "KOSPI", "P10102": "KOSDAQ"}
    else:
        mapping = {"0": "KOSPI", "1": "KOSDAQ"}
    market = mapping.get(raw)
    _require(market is not None, f"{endpoint}_UNSUPPORTED_MARKET_CODE")
    return market


def _validate_no_sensitive_keys(context: Mapping[str, Any]) -> None:
    keys = [str(key).lower() for key in context]
    leaked = [
        key for key in keys
        if any(part in key for part in SENSITIVE_KEY_PARTS)
    ]
    _require(not leaked, "SENSITIVE_REQUEST_CONTEXT_KEY_PRESENT")


def _payload_bytes(value: Any) -> bytes:
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytearray):
        return bytes(value)
    if isinstance(value, bytes):
        return value
    raise VerificationError("RAW_PAYLOAD_MUST_BE_BYTES")


def _request_date_time(date_text: str, time_text: Any) -> datetime:
    _require(isinstance(date_text, str) and re.fullmatch(r"\d{8}", date_text) is not None,
             "KA90005_REQUEST_DATE_INVALID")
    clock = str(time_text).strip()
    _require(re.fullmatch(r"\d{6}", clock) is not None, "KA90005_CNTR_TM_INVALID")
    try:
        day = datetime.strptime(date_text, "%Y%m%d").date()
        clock_time = datetime.strptime(clock, "%H%M%S").time()
    except ValueError as exc:
        raise VerificationError("KA90005_DATE_OR_CNTR_TM_IMPOSSIBLE") from exc
    return datetime.combine(day, clock_time, tzinfo=SEOUL)


def _verify_approval(
    approval: dict[str, Any],
    run_root: Path,
) -> tuple[datetime, datetime, datetime, str]:
    approval_id = approval.get("approval_id")
    profile = APPROVED_RUN_PROFILES.get(approval_id)
    _require(profile is not None, "APPROVAL_REFERENCE_NOT_ALLOWLISTED")
    _require(approval.get("harness_head") == EXPECTED_HARNESS_HEAD,
             "APPROVED_HARNESS_HEAD_MISMATCH")
    _require(approval.get("base_head") == EXPECTED_BASE_HEAD,
             "APPROVED_BASE_HEAD_MISMATCH")
    _require(approval.get("approved_window_start") == profile["approved_window_start"],
             "APPROVED_WINDOW_START_MISMATCH")
    _require(approval.get("approved_window_end") == profile["approved_window_end"],
             "APPROVED_WINDOW_END_MISMATCH")
    _require(approval.get("capture_branch") == profile["capture_branch"],
             "CAPTURE_BRANCH_MISMATCH")
    _require(approval.get("capture_date_kst", profile["capture_date_kst"]) ==
             profile["capture_date_kst"], "APPROVED_CAPTURE_DATE_MISMATCH")
    expected = approval.get("expected_run_root")
    _require(isinstance(expected, str) and
             os.path.normcase(os.path.abspath(expected)) ==
             os.path.normcase(str(run_root)),
             "APPROVAL_RUN_ROOT_MISMATCH")
    start = _aware_datetime(approval.get("approved_window_start"), "APPROVED_WINDOW_START")
    end = _aware_datetime(approval.get("approved_window_end"), "APPROVED_WINDOW_END")
    captured = _aware_datetime(approval.get("capture_started_at"), "CAPTURE_STARTED_AT")
    _require(start <= captured <= end, "CAPTURE_START_OUTSIDE_APPROVED_WINDOW")
    _require(approval.get("approved_markets") == ["KOSPI", "KOSDAQ"],
             "APPROVED_MARKETS_MISMATCH")
    _require(approval.get("approved_endpoints") == ["ka90005", "ka20001", "ka10051"],
             "APPROVED_ENDPOINTS_MISMATCH")
    _require(approval.get("read_only") is True and approval.get("execution_enabled") is False,
             "APPROVAL_SAFETY_FLAGS_MISMATCH")
    return start, end, captured, profile["capture_date_kst"]

def _load_records(db_path: Path, capture_ids: list[str]) -> list[dict[str, Any]]:
    uri = "file:" + quote(str(db_path.resolve()).replace("\\", "/"), safe="/:") + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only=ON")
        query_only = conn.execute("PRAGMA query_only").fetchone()[0]
        _require(query_only == 1, "SQLITE_QUERY_ONLY_NOT_ENABLED")
        placeholders = ",".join("?" for _ in capture_ids)
        rows = conn.execute(
            f"SELECT capture_id, store_sequence, session_id, collector_id, "
            f"collector_sequence, source, source_channel, source_endpoint, "
            f"transport, capture_type, asset_class, market, source_time_raw, "
            f"source_time, source_time_quality, received_at, capture_completed_at, "
            f"request_context_json, payload_encoding, payload_raw, payload_sha256, "
            f"payload_size_bytes, transport_status, validation_json "
            f"FROM raw_capture WHERE capture_id IN ({placeholders})",
            capture_ids,
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def _normalize_record(record: dict[str, Any]) -> list[dict[str, Any]]:
    endpoint = record["source_endpoint"]
    if endpoint == "ka90005":
        return normalize_ka90005_capture(record)
    if endpoint == "ka20001":
        return normalize_ka20001_capture(record)
    if endpoint == "ka10051":
        return normalize_ka10051_capture(record)
    raise VerificationError("UNAPPROVED_ENDPOINT")


def verify_run(
    run_root: Path,
    *,
    approval_path: Path,
    observed_at: datetime | None = None,
    output_path: Path | None = None,
    canonical_checkout: Path | None = None,
) -> dict[str, Any]:
    run_root = run_root.expanduser().resolve(strict=True)
    _require(run_root.is_dir(), "RUN_ROOT_NOT_DIRECTORY")
    if canonical_checkout is not None:
        canonical = canonical_checkout.expanduser().resolve()
        _require(run_root != canonical, "CANONICAL_CHECKOUT_CANNOT_BE_RUN_ROOT")
    _require(not (run_root / ".git").exists(), "RUN_ROOT_MUST_NOT_BE_A_CHECKOUT")

    manifest_path = run_root / "manifest.json"
    db_path = run_root / "raw.sqlite3"
    approval_path = approval_path.expanduser().resolve(strict=True)
    _require(manifest_path.is_file(), "MANIFEST_NOT_FOUND")
    _require(db_path.is_file(), "RUN_SCOPED_DATABASE_NOT_FOUND")
    _require(approval_path.parent == run_root, "APPROVAL_RECORD_MUST_BE_IN_RUN_ROOT")

    approval_bytes = approval_path.read_bytes()
    approval = _json_object(approval_bytes, "APPROVAL_RECORD")
    approved_start, approved_end, capture_started, approved_capture_date = _verify_approval(approval, run_root)
    _require(approval_path.name == "bwu18-approval-record.json",
             "APPROVAL_RECORD_FILENAME_MISMATCH")

    before_hash = _sha256_file(db_path)
    manifest_bytes = manifest_path.read_bytes()
    manifest = _json_object(manifest_bytes, "MANIFEST")
    observed_at = observed_at or datetime.now(SEOUL)
    _require(observed_at.tzinfo is not None and observed_at.utcoffset() is not None,
             "OBSERVED_AT_MUST_INCLUDE_TIMEZONE_OFFSET")

    _require(manifest.get("status") == "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS",
             "MANIFEST_STATUS_NOT_PASS")
    _require(manifest.get("environment") == "PRODUCTION", "MANIFEST_ENVIRONMENT_NOT_PRODUCTION")
    _require(manifest.get("read_only") is True, "MANIFEST_READ_ONLY_NOT_TRUE")
    _require(manifest.get("execution_enabled") is False, "MANIFEST_EXECUTION_NOT_DISABLED")
    _require(manifest.get("direct_runtime_auto_promotion") is False,
             "MANIFEST_AUTO_PROMOTION_NOT_DISABLED")
    _require(manifest.get("capture_date_kst") == approved_capture_date,
             "MANIFEST_CAPTURE_DATE_MISMATCH")
    _require(manifest.get("db_path") is not None and
             Path(str(manifest["db_path"])).resolve() == db_path,
             "MANIFEST_DATABASE_PATH_MISMATCH")
    session_id = manifest.get("session_id")
    _require(isinstance(session_id, str) and bool(session_id), "MANIFEST_SESSION_ID_MISSING")

    captures = manifest.get("captures")
    _require(isinstance(captures, list) and len(captures) == 6,
             "MANIFEST_MUST_CONTAIN_EXACTLY_SIX_CAPTURES")

    pairs: list[tuple[str, str]] = []
    capture_ids: list[str] = []
    manifest_by_id: dict[str, dict[str, Any]] = {}
    previous_sequence = -1
    for index, item in enumerate(captures):
        _require(isinstance(item, dict), f"MANIFEST_CAPTURE_{index}_NOT_OBJECT")
        market = item.get("market")
        endpoint = item.get("endpoint")
        _require(isinstance(market, str) and isinstance(endpoint, str),
                 f"MANIFEST_CAPTURE_{index}_IDENTITY_MISSING")
        pair = (market, endpoint)
        pairs.append(pair)
        capture_id = item.get("capture_id")
        _require(isinstance(capture_id, str) and bool(capture_id),
                 f"MANIFEST_CAPTURE_{index}_ID_MISSING")
        _require(capture_id not in manifest_by_id, "DUPLICATE_MANIFEST_CAPTURE_ID")
        sequence = _positive_int(item.get("store_sequence"), "MANIFEST_STORE_SEQUENCE")
        _require(sequence > previous_sequence, "MANIFEST_STORE_SEQUENCE_NOT_STRICTLY_INCREASING")
        previous_sequence = sequence
        _require(item.get("status") == "PERSISTED", "MANIFEST_CAPTURE_NOT_PERSISTED")
        summary = item.get("summary")
        _require(isinstance(summary, dict), "MANIFEST_SUMMARY_MISSING")
        code = summary.get("return_code")
        _require(type(code) is int and code == 0, "MANIFEST_RETURN_CODE_NOT_NUMERIC_ZERO")
        manifest_by_id[capture_id] = item
        capture_ids.append(capture_id)
    _require(set(pairs) == EXPECTED_PAIRS and len(set(pairs)) == 6,
             "MANIFEST_CAPTURE_PAIR_SET_MISMATCH")

    records = _load_records(db_path, capture_ids)
    _require(len(records) == 6, "RAW_DATABASE_CAPTURE_COUNT_MISMATCH")
    by_id = {str(row["capture_id"]): row for row in records}
    _require(len(by_id) == 6 and set(by_id) == set(capture_ids),
             "RAW_DATABASE_CAPTURE_ID_JOIN_MISMATCH")

    _require(isinstance(observed_at, datetime), "OBSERVED_AT_INVALID")
    observed_iso = observed_at.isoformat()
    market_results: dict[str, dict[str, Any]] = {
        "KOSPI": {"captures": {}, "latest_ka90005_source_time": None,
                  "ka90005_source_age_seconds": None},
        "KOSDAQ": {"captures": {}, "latest_ka90005_source_time": None,
                   "ka90005_source_age_seconds": None},
    }
    sequences: list[int] = []
    collector_sequences: list[int] = []
    ka90005_freshness: list[bool] = []
    raw_source_missing = 0

    for item in captures:
        capture_id = str(item["capture_id"])
        market = str(item["market"])
        endpoint = str(item["endpoint"])
        record = by_id[capture_id]
        _require(record["session_id"] == session_id, "RAW_SESSION_ID_MISMATCH")
        _require(record["source"] == "KIWOOM", "RAW_SOURCE_MISMATCH")
        _require(record["source_channel"] == "KIWOOM_REST", "RAW_SOURCE_CHANNEL_MISMATCH")
        _require(record["source_endpoint"] == endpoint, "RAW_ENDPOINT_MISMATCH")
        _require(record["transport"] == "REST", "RAW_TRANSPORT_MISMATCH")
        _require(record["capture_type"] == "RAW_REST_RESPONSE", "RAW_CAPTURE_TYPE_MISMATCH")
        _require(record["transport_status"] == "HTTP_200", "RAW_TRANSPORT_STATUS_NOT_200")
        if record["market"] is not None:
            _require(record["market"] == market, "RAW_MARKET_COLUMN_MISMATCH")

        sequence = _positive_int(record["store_sequence"], "RAW_STORE_SEQUENCE")
        collector_sequence = _positive_int(record["collector_sequence"], "RAW_COLLECTOR_SEQUENCE")
        _require(sequence == item["store_sequence"], "MANIFEST_RAW_STORE_SEQUENCE_MISMATCH")
        sequences.append(sequence)
        collector_sequences.append(collector_sequence)

        context = _json_object(record["request_context_json"], "REQUEST_CONTEXT")
        _require(context == item.get("request_context"),
                 "MANIFEST_RAW_REQUEST_CONTEXT_MISMATCH")
        _validate_no_sensitive_keys(context)
        _require(_market_from_request(endpoint, context) == market,
                 "REQUEST_CONTEXT_MARKET_MISMATCH")
        if endpoint == "ka90005":
            _require(context.get("date") == approved_capture_date,
                     "KA90005_REQUEST_DATE_MISMATCH")
        elif endpoint == "ka20001":
            expected_code = "001" if market == "KOSPI" else "101"
            _require(str(context.get("inds_cd")) == expected_code,
                     "KA20001_AGGREGATE_CODE_MISMATCH")

        payload_raw = _payload_bytes(record["payload_raw"])
        _require(record["payload_encoding"] == "UTF8_TEXT", "RAW_PAYLOAD_ENCODING_MISMATCH")
        payload_hash = _sha256_bytes(payload_raw)
        _require(payload_hash == record["payload_sha256"] == item.get("payload_sha256"),
                 "PAYLOAD_SHA256_MISMATCH")
        payload_size = len(payload_raw)
        _require(type(record["payload_size_bytes"]) is int and
                 type(item.get("payload_size_bytes")) is int and
                 payload_size == record["payload_size_bytes"] == item.get("payload_size_bytes"),
                 "PAYLOAD_SIZE_MISMATCH")
        payload = _json_object(payload_raw, "RAW_PAYLOAD")
        return_code = payload.get("return_code")
        _require(type(return_code) is int and return_code == 0,
                 "RAW_PAYLOAD_RETURN_CODE_NOT_NUMERIC_ZERO")
        _require(return_code == item["summary"]["return_code"],
                 "MANIFEST_RAW_RETURN_CODE_MISMATCH")

        validation = _json_object(record["validation_json"], "RAW_VALIDATION")
        _require(validation.get("http_status") == 200 and validation.get("body_present") is True,
                 "RAW_HTTP_VALIDATION_MISMATCH")

        received_at = _aware_datetime(record["received_at"], "RECEIVED_AT")
        completed_at = _aware_datetime(record["capture_completed_at"], "CAPTURE_COMPLETED_AT")
        _require(received_at >= capture_started - timedelta(seconds=CLOCK_SKEW_TOLERANCE_SECONDS),
                 "RAW_RECEIVED_AT_PRECEDES_CAPTURE_START")
        _require(approved_start <= received_at <= approved_end,
                 "RAW_RECEIVED_AT_OUTSIDE_APPROVED_WINDOW")
        _require(approved_start <= completed_at <= approved_end,
                 "RAW_CAPTURE_COMPLETED_AT_OUTSIDE_APPROVED_WINDOW")
        _require(received_at <= completed_at + timedelta(seconds=CLOCK_SKEW_TOLERANCE_SECONDS),
                 "CAPTURE_COMPLETED_BEFORE_RECEIVED_AT")
        _require(observed_at.astimezone(timezone.utc) >= completed_at.astimezone(timezone.utc),
                 "OBSERVED_AT_PRECEDES_CAPTURE_COMPLETION")

        raw_source_raw = record["source_time_raw"]
        raw_source = record["source_time"]
        raw_source_quality = record["source_time_quality"]
        _require(raw_source_raw is None, "RAW_SOURCE_TIME_RAW_CONTRACT_CHANGED")
        if raw_source is None and raw_source_quality == "MISSING":
            raw_source_missing += 1
        elif raw_source is not None:
            _aware_datetime(raw_source, "RAW_SOURCE_TIME")
        else:
            raise VerificationError("RAW_SOURCE_TIME_QUALITY_INCONSISTENT")

        normalized_record = dict(record)
        normalized_record["request_context_json"] = record["request_context_json"]
        normalized_record["payload_raw"] = payload_raw
        candidates = _normalize_record(normalized_record)
        _require(isinstance(candidates, list) and bool(candidates),
                 f"{endpoint}_NORMALIZER_RETURNED_NO_CANDIDATES")
        qualities = {candidate.get("source_time_quality") for candidate in candidates}
        source_values = [candidate.get("source_time") for candidate in candidates]

        if endpoint == "ka90005":
            rows = payload.get("prm_trde_trnsn")
            _require(isinstance(rows, list) and bool(rows), "KA90005_ROWS_MISSING")
            summary_count = item["summary"].get("row_count")
            _require(type(summary_count) is int and summary_count == len(rows),
                     "KA90005_MANIFEST_ROW_COUNT_MISMATCH")
            _require(len(candidates) == len(rows), "KA90005_NORMALIZER_ROW_COUNT_MISMATCH")
            _require(qualities == {"DERIVED_DATE"}, "KA90005_NORMALIZER_QUALITY_NOT_DERIVED_DATE")
            request_date = str(context.get("date", ""))
            times: list[datetime] = []
            for index, (raw_row, candidate) in enumerate(zip(rows, candidates)):
                _require(isinstance(raw_row, dict), "KA90005_PAYLOAD_ROW_NOT_OBJECT")
                derived = _request_date_time(request_date, raw_row.get("cntr_tm"))
                candidate_time = _aware_datetime(candidate.get("source_time"),
                                                 f"KA90005_NORMALIZED_SOURCE_TIME_{index}")
                _require(candidate_time == derived, "KA90005_NORMALIZED_SOURCE_TIME_MISMATCH")
                _require(candidate.get("market") == market,
                         "KA90005_NORMALIZED_MARKET_MISMATCH")
                _require(derived <= received_at + timedelta(seconds=CLOCK_SKEW_TOLERANCE_SECONDS),
                         "KA90005_SOURCE_TIME_AFTER_RECEIVED_AT")
                _require(received_at <= completed_at + timedelta(seconds=CLOCK_SKEW_TOLERANCE_SECONDS),
                         "KA90005_RECEIVE_COMPLETION_ORDER_INVALID")
                times.append(derived)
            latest = max(times)
            age = (observed_at.astimezone(timezone.utc) -
                   latest.astimezone(timezone.utc)).total_seconds()
            fresh = 0 <= age <= MAX_SOURCE_AGE_SECONDS
            ka90005_freshness.append(fresh)
            market_results[market]["latest_ka90005_source_time"] = latest.isoformat()
            market_results[market]["ka90005_source_age_seconds"] = round(age, 3)
            market_results[market]["captures"][endpoint] = {
                "capture_id": capture_id,
                "store_sequence": sequence,
                "payload_sha256": payload_hash,
                "payload_size_bytes": payload_size,
                "row_count": len(rows),
                "raw_source_time_quality": raw_source_quality,
                "normalized_source_time_quality": "DERIVED_DATE",
                "oldest_payload_source_time": min(times).isoformat(),
                "latest_payload_source_time": latest.isoformat(),
                "age_seconds_at_observation": round(age, 3),
                "freshness": "PASS" if fresh else "FAIL",
            }
        else:
            _require(qualities == {"MISSING"}, f"{endpoint}_NORMALIZER_QUALITY_NOT_MISSING")
            _require(all(value is None for value in source_values),
                     f"{endpoint}_MUST_NOT_FALL_BACK_TO_RECEIVED_AT")
            if endpoint == "ka10051":
                rows = payload.get("inds_netprps")
                _require(isinstance(rows, list), "KA10051_ROWS_MISSING")
                aggregate_code = "001" if market == "KOSPI" else "101"
                aggregate = [
                    row for row in rows
                    if isinstance(row, dict) and str(row.get("inds_cd")) == aggregate_code
                ]
                _require(len(aggregate) == 1, "KA10051_AGGREGATE_ROW_COUNT_NOT_ONE")
                summary_count = item["summary"].get("row_count")
                _require(type(summary_count) is int and summary_count == len(rows),
                         "KA10051_MANIFEST_ROW_COUNT_MISMATCH")
            market_results[market]["captures"][endpoint] = {
                "capture_id": capture_id,
                "store_sequence": sequence,
                "payload_sha256": payload_hash,
                "payload_size_bytes": payload_size,
                "raw_source_time_quality": raw_source_quality,
                "normalized_source_time_quality": "MISSING",
                "source_time_gate": "UNVERIFIED",
            }

    _require(raw_source_missing == 6, "RAW_LAYER_SOURCE_TIME_CONTRACT_CHANGED")
    _require(sequences == sorted(sequences) and len(set(sequences)) == 6,
             "STORE_SEQUENCE_DUPLICATE_OR_OUT_OF_ORDER")
    _require(len(collector_sequences) == 6, "COLLECTOR_SEQUENCE_INVALID")
    after_hash = _sha256_file(db_path)
    _require(before_hash == after_hash, "DATABASE_BYTES_CHANGED_DURING_READ_ONLY_AUDIT")

    ka90005_gate = "PASS" if all(ka90005_freshness) else "FAIL"
    report = {
        "verifier": VERIFIER_VERSION,
        "source_revision": EXPECTED_HARNESS_HEAD,
        "base_revision": EXPECTED_BASE_HEAD,
        "classification": "BWU18_EVIDENCE_AUDIT_PASS_LIMITED",
        "run_identity": {
            "run_root": str(run_root),
            "session_id": session_id,
            "capture_date_kst": manifest["capture_date_kst"],
            "capture_started_at": capture_started.isoformat(),
            "observed_at": observed_iso,
            "approved_window_start": approved_start.isoformat(),
            "approved_window_end": approved_end.isoformat(),
            "approval_id": approval.get("approval_id"),
        },
        "input_hashes": {
            "manifest_sha256": _sha256_bytes(manifest_bytes),
            "approval_record_sha256": _sha256_bytes(approval_bytes),
            "database_sha256_before": before_hash,
            "database_sha256_after": after_hash,
            "database_unchanged": before_hash == after_hash,
        },
        "manifest_gate": "PASS",
        "cursor_lineage_gate": "PASS",
        "store_sequences": sequences,
        "collector_sequences": collector_sequences,
        "raw_layer_source_time_missing_count": raw_source_missing,
        "ka90005_source_time_gate": ka90005_gate,
        "ka20001_source_time_gate": "UNVERIFIED",
        "ka10051_source_time_gate": "UNVERIFIED",
        "all_markets_fresh_input_gate": "NOT_PROVEN",
        "maximum_source_age_seconds": MAX_SOURCE_AGE_SECONDS,
        "clock_skew_tolerance_seconds": CLOCK_SKEW_TOLERANCE_SECONDS,
        "market_results": market_results,
        "policy": {
            "received_at_substitution": False,
            "normalized_at_substitution": False,
            "provider_network_calls": False,
            "consumer_or_adapter_operations": False,
            "database_mutated": False,
            "auto_promotion": False,
            "execution_enabled": False,
            "orders_authorized": False,
        },
        "limitations": [
            "Raw capture source_time fields are MISSING for all six records under the current raw-builder contract.",
            "ka90005 source time is separately derived by the existing normalizer from request date + payload cntr_tm; only the latest payload time per market is tested against the 300-second ceiling.",
            "ka20001 and ka10051 normalizer source_time remain MISSING and are UNVERIFIED.",
            "All-markets Fresh Input Gate and Production Recovery remain NOT_PROVEN.",
        ],
    }

    if output_path is not None:
        output_path = output_path.expanduser().resolve()
        _require(output_path.parent == run_root, "REPORT_MUST_BE_IN_RUN_ROOT")
        _require(not output_path.exists(), "REPORT_OUTPUT_ALREADY_EXISTS")
        with output_path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Offline, read-only BWU-18 source-time and cursor evidence verifier."
    )
    parser.add_argument("--run-root", required=True)
    parser.add_argument("--approval-record", required=True)
    parser.add_argument("--observed-at", default=None,
                        help="Optional offset-aware ISO-8601 timestamp; defaults to current KST.")
    parser.add_argument("--output", default=None,
                        help="New report path under --run-root; existing files are never overwritten.")
    parser.add_argument("--canonical-checkout",
                        default=r"D:\chatgpr\AI-Kiwoom-Gateway")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    observed = _aware_datetime(args.observed_at, "OBSERVED_AT") if args.observed_at else None
    try:
        report = verify_run(
            Path(args.run_root),
            approval_path=Path(args.approval_record),
            observed_at=observed,
            output_path=Path(args.output) if args.output else None,
            canonical_checkout=Path(args.canonical_checkout),
        )
    except (VerificationError, OSError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(json.dumps({
            "verifier": VERIFIER_VERSION,
            "classification": "BWU18_EVIDENCE_AUDIT_FAIL",
            "error": str(exc),
            "database_mutated": False,
            "provider_network_calls": False,
            "consumer_or_adapter_operations": False,
        }, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
