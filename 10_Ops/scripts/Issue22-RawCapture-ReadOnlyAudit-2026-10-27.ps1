# AI-Kiwoom-Gateway Issue #22 — bounded offline Raw DB audit
# Approved scope: the exact candidate DB, read-only SQLite, pinned local source checkout.
# No network, provider/OAuth, Consumer/Poller runtime, config changes, cursor operations,
# source checkout writes, or modifications to the canonical checkout.

$ErrorActionPreference = 'Stop'
$StartedAt = Get-Date
$OutputBase = 'D:\chatgpr'
$DbPath = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\raw.sqlite3'
$ManifestPath = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\manifest.json'
$SourceRoot = 'D:\chatgpr\Issue22-RawCapture-NormalizerDryRun-20261025-224127-516216\source-pinned'
$ExpectedSourceHead = 'cc4d749c024caf7a659a876cbb8f28470c81b33b'
$ExpectedDbLength = [long]196608
$ExpectedDbLastWriteUtc = [datetime]::Parse('2026-10-26T00:49:58.0890270Z').ToUniversalTime()

if (-not (Test-Path -LiteralPath $OutputBase -PathType Container)) {
    Write-Output 'AUDIT_STATUS=BLOCKED_OUTPUT_ROOT_NOT_FOUND'
    Write-Output "OUTPUT_ROOT=$OutputBase"
    exit 20
}
$OutputBaseItem = Get-Item -LiteralPath $OutputBase -Force
if (($OutputBaseItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
    Write-Output 'AUDIT_STATUS=BLOCKED_OUTPUT_ROOT_IS_REPARSE_POINT'
    exit 20
}

$RunId = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), ([guid]::NewGuid().ToString('N').Substring(0, 8))
$ReportRoot = Join-Path $OutputBase ("Issue22-RawCapture-ReadOnlyAudit-" + $RunId)
if (Test-Path -LiteralPath $ReportRoot) {
    Write-Output 'AUDIT_STATUS=BLOCKED_OUTPUT_PATH_ALREADY_EXISTS'
    Write-Output "REPORT_ROOT=$ReportRoot"
    exit 20
}
New-Item -ItemType Directory -Path $ReportRoot -ErrorAction Stop | Out-Null
$TranscriptPath = Join-Path $ReportRoot 'transcript.txt'
$WorkerPath = Join-Path $ReportRoot 'issue22_readonly_audit_worker.py'
$AuditJsonPath = Join-Path $ReportRoot 'audit-report.json'
$AuditTxtPath = Join-Path $ReportRoot 'audit-report.txt'
$TranscriptStarted = $false
$OldPythonPath = $env:PYTHONPATH
$ExitCode = 20

$PythonWorker = @'
from __future__ import annotations
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(sys.argv[1])
MANIFEST_PATH = Path(sys.argv[2])
REPORT_PATH = Path(sys.argv[3])
EXPECTED_ENDPOINTS = ("ka90005", "ka20001", "ka10051")
EXPECTED_MARKETS = ("KOSPI", "KOSDAQ")
REQUIRED_COLUMNS = {
    "capture_id", "store_sequence", "collector_id", "collector_sequence",
    "request_id", "source_endpoint", "received_at", "request_context_json",
    "payload_raw", "payload_sha256", "payload_size_bytes", "session_id",
    "payload_encoding", "capture_fidelity", "transport_status",
}
now = datetime.now(timezone.utc)

def parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt.astimezone(timezone.utc)

def age_summary(values):
    ages = []
    invalid = 0
    future = 0
    for value in values:
        dt = parse_timestamp(value)
        if dt is None:
            invalid += 1
            continue
        age = (now - dt).total_seconds()
        ages.append(age)
        if age < 0:
            future += 1
    return {
        "timestamp_count": len(values),
        "parsed_aware_count": len(ages),
        "invalid_or_naive_count": invalid,
        "future_timestamp_count": future,
        "minimum_age_seconds": min(ages) if ages else None,
        "maximum_age_seconds": max(ages) if ages else None,
        "all_ages_between_zero_and_300_seconds": bool(ages) and invalid == 0 and future == 0 and all(0 <= x <= 300 for x in ages),
    }

def collect_manifest_timestamps(obj, found):
    if isinstance(obj, dict):
        for key, value in obj.items():
            k = str(key).casefold()
            if k in {"received_at", "capture_completed_at", "completed_at", "captured_at"} and isinstance(value, str):
                found.setdefault(k, []).append(value)
            else:
                collect_manifest_timestamps(value, found)
    elif isinstance(obj, list):
        for item in obj:
            collect_manifest_timestamps(item, found)

report = {
    "schema_version": "1.0",
    "task": "Issue #22 bounded offline read-only Raw DB audit",
    "audit_observed_at_utc": now.isoformat(),
    "database_path": str(DB_PATH),
    "manifest_path": str(MANIFEST_PATH),
    "source_pin_expected": "cc4d749c024caf7a659a876cbb8f28470c81b33b",
    "audit_status": "AUDIT_FAILED",
    "sqlite_quick_check": "NOT_RUN",
    "schema_status": "NOT_RUN",
    "manifest_status": "NOT_READ",
    "raw_rows_targeted": 0,
    "payload_integrity_pass": 0,
    "payload_integrity_fail": 0,
    "normalization_pass": 0,
    "normalization_fail": 0,
    "normalized_event_count": 0,
    "missing_source_time_event_count": 0,
    "quality_gate_action_counts": {},
    "source_time_quality_counts": {},
    "expected_market_endpoint_pairs": sorted([f"{m}:{e}" for m in EXPECTED_MARKETS for e in EXPECTED_ENDPOINTS]),
    "market_endpoint_pairs_found": [],
    "missing_market_endpoint_pairs": [],
    "rows": [],
    "manifest_timestamp_age_summaries": {},
    "safety": {
        "sqlite_uri_mode_ro": True,
        "pragma_query_only_on": True,
        "database_write_attempted": False,
        "file_copy_attempted": False,
        "network_request_made": False,
        "provider_or_oauth_called": False,
        "consumer_or_poller_started": False,
        "cursor_selected_or_changed": False,
        "configuration_changed": False,
        "canonical_checkout_touched": False,
    },
}

try:
    from ai_kiwoom_gateway.consumer.market_rest_bridge import normalize_market_capture
    from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload
except Exception as exc:
    report["audit_status"] = "BLOCKED_SOURCE_IMPORT"
    report["error_type"] = type(exc).__name__
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("AUDIT_STATUS=BLOCKED_SOURCE_IMPORT")
    print("ERROR_TYPE=" + type(exc).__name__)
    sys.exit(20)

manifest_times = {}
if MANIFEST_PATH.is_file():
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8-sig"))
        collect_manifest_timestamps(manifest, manifest_times)
        report["manifest_status"] = "PARSED"
        for key in ("received_at", "capture_completed_at", "completed_at", "captured_at"):
            vals = manifest_times.get(key, [])
            if vals:
                report["manifest_timestamp_age_summaries"][key] = age_summary(vals)
    except Exception as exc:
        report["manifest_status"] = "PARSE_FAILED"
        report["manifest_error_type"] = type(exc).__name__
else:
    report["manifest_status"] = "NOT_FOUND"

conn = None
try:
    db_uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"
    conn = sqlite3.connect(db_uri, uri=True, timeout=2.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    quick_rows = conn.execute("PRAGMA quick_check").fetchall()
    quick_values = [str(row[0]) for row in quick_rows]
    report["sqlite_quick_check"] = "PASS" if quick_values == ["ok"] else "FAIL"
    if report["sqlite_quick_check"] != "PASS":
        report["sqlite_quick_check_details"] = {"result_count": len(quick_values), "non_ok_result_count": sum(v != "ok" for v in quick_values)}

    table_exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='raw_capture'"
    ).fetchone() is not None
    if not table_exists:
        report["schema_status"] = "FAIL_RAW_CAPTURE_TABLE_MISSING"
        raise RuntimeError("RAW_CAPTURE_TABLE_MISSING")

    columns = {str(row["name"]) for row in conn.execute("PRAGMA table_info(raw_capture)").fetchall()}
    missing_columns = sorted(REQUIRED_COLUMNS - columns)
    report["schema_status"] = "PASS" if not missing_columns else "FAIL_REQUIRED_COLUMNS_MISSING"
    if missing_columns:
        report["missing_required_columns"] = missing_columns
        raise RuntimeError("REQUIRED_SCHEMA_COLUMNS_MISSING")

    query = """
        SELECT capture_id, store_sequence, collector_id, collector_sequence,
               request_id, source_endpoint, received_at, request_context_json,
               payload_raw, payload_sha256, payload_size_bytes, session_id,
               payload_encoding, capture_fidelity, transport_status
        FROM raw_capture
        WHERE source_endpoint IN ('ka90005', 'ka20001', 'ka10051')
        ORDER BY store_sequence ASC
    """
    db_rows = [dict(row) for row in conn.execute(query).fetchall()]
    report["raw_rows_targeted"] = len(db_rows)

    try:
        from datetime import datetime as _dt
        normalized_at = _dt.now(timezone.utc)
        from ai_kiwoom_gateway.consumer.market_rest_bridge import normalize_market_capture as _normalize
        integrity_pass = 0
        integrity_fail = 0
        normalization_pass = 0
        normalization_fail = 0
        normalized_event_count = 0
        missing_source_time_count = 0
        quality_actions = Counter()
        source_qualities = Counter()
        pairs = set()
        row_summaries = []

        for row in db_rows:
            endpoint = str(row.get("source_endpoint", ""))
            context = {}
            market = None
            context_status = "INVALID"
            try:
                ctx_raw = row.get("request_context_json")
                if isinstance(ctx_raw, bytes):
                    ctx_raw = ctx_raw.decode("utf-8")
                if isinstance(ctx_raw, str):
                    context = json.loads(ctx_raw)
                elif isinstance(ctx_raw, dict):
                    context = ctx_raw
                if isinstance(context, dict):
                    market = {"0": "KOSPI", "1": "KOSDAQ"}.get(str(context.get("mrkt_tp")))
                    context_status = "MAPPED" if market else "MARKET_CODE_UNMAPPED"
            except Exception:
                context_status = "INVALID_JSON_OR_SHAPE"

            pair = f"{market}:{endpoint}" if market else None
            if pair:
                pairs.add(pair)

            received_value = row.get("received_at")
            received_dt = parse_timestamp(received_value if isinstance(received_value, str) else str(received_value))
            received_age = (now - received_dt).total_seconds() if received_dt else None
            received_age_pass = received_age is not None and 0 <= received_age <= 300

            payload_status = "PASS"
            try:
                payload = row.get("payload_raw")
                if isinstance(payload, memoryview):
                    payload = payload.tobytes()
                if isinstance(payload, bytearray):
                    payload = bytes(payload)
                if not isinstance(payload, bytes):
                    raise ValueError("PAYLOAD_TYPE_INVALID")
                verify_raw_payload(
                    payload_raw=payload,
                    expected_sha256=str(row.get("payload_sha256", "")),
                    expected_size_bytes=int(row.get("payload_size_bytes", -1)),
                )
                integrity_pass += 1
            except Exception as exc:
                payload_status = "FAIL"
                integrity_fail += 1
                payload_error_type = type(exc).__name__
            else:
                payload_error_type = None

            normalize_status = "PASS"
            events = []
            normalize_error_type = None
            if payload_status == "PASS":
                try:
                    events = _normalize(row, normalized_at=normalized_at)
                    normalization_pass += 1
                except Exception as exc:
                    normalize_status = "FAIL"
                    normalization_fail += 1
                    normalize_error_type = type(exc).__name__
            else:
                normalize_status = "SKIPPED_INTEGRITY_FAIL"
                normalization_fail += 1

            event_types = Counter()
            per_row_actions = Counter()
            per_row_missing_source_time = 0
            for event in events:
                normalized_event_count += 1
                event_type = str(event.get("event_type", "UNKNOWN"))
                event_types[event_type] += 1
                q = event.get("quality_report")
                action = q.get("gate_action") if isinstance(q, dict) else None
                action = action if action in {"ACCEPT", "DEGRADED", "BLOCK", "UNKNOWN"} else "UNKNOWN"
                quality_actions[action] += 1
                per_row_actions[action] += 1
                sq = event.get("source_time_quality")
                sq = sq if sq in {"VERIFIED", "MISSING", "UNVERIFIED", "INVALID", "UNKNOWN"} else "UNKNOWN"
                source_qualities[sq] += 1
                if event.get("source_time") is None or sq in {"MISSING", "UNVERIFIED", "INVALID", "UNKNOWN"}:
                    per_row_missing_source_time += 1
                    missing_source_time_count += 1

            row_summaries.append({
                "store_sequence": row.get("store_sequence"),
                "source_endpoint": endpoint,
                "derived_market": market,
                "request_context_market_mapping": context_status,
                "received_at_utc": received_dt.isoformat() if received_dt else None,
                "received_at_age_seconds_at_audit": round(received_age, 3) if received_age is not None else None,
                "received_at_within_300_second_reference": bool(received_age_pass),
                "payload_integrity": payload_status,
                "payload_error_type": payload_error_type,
                "normalization": normalize_status,
                "normalization_error_type": normalize_error_type,
                "normalized_market_event_count": len(events),
                "normalized_event_types": dict(sorted(event_types.items())),
                "quality_gate_action_counts": dict(sorted(per_row_actions.items())),
                "missing_or_unverified_source_time_event_count": per_row_missing_source_time,
            })

        expected_pairs = set(report["expected_market_endpoint_pairs"])
        missing_pairs = sorted(expected_pairs - pairs)
        report["payload_integrity_pass"] = integrity_pass
        report["payload_integrity_fail"] = integrity_fail
        report["normalization_pass"] = normalization_pass
        report["normalization_fail"] = normalization_fail
        report["normalized_event_count"] = normalized_event_count
        report["missing_source_time_event_count"] = missing_source_time_count
        report["quality_gate_action_counts"] = dict(sorted(quality_actions.items()))
        report["quality_gate_block_count"] = quality_actions.get("BLOCK", 0)
        report["source_time_quality_counts"] = dict(sorted(source_qualities.items()))
        report["market_endpoint_pairs_found"] = sorted(pairs)
        report["missing_market_endpoint_pairs"] = missing_pairs
        report["rows"] = row_summaries

        row_received_ages = [r["received_at_age_seconds_at_audit"] for r in row_summaries]
        valid_ages = [x for x in row_received_ages if isinstance(x, (int, float))]
        report["received_at_age_summary"] = {
            "row_count": len(row_summaries),
            "valid_aware_timestamp_count": len(valid_ages),
            "invalid_or_naive_timestamp_count": len(row_summaries) - len(valid_ages),
            "maximum_age_seconds_at_audit": max(valid_ages) if valid_ages else None,
            "all_rows_within_300_second_reference": len(valid_ages) == len(row_summaries) and len(valid_ages) > 0 and all(0 <= x <= 300 for x in valid_ages),
        }
        report["source_time_freshness_status"] = (
            "UNVERIFIED_BLOCKED" if missing_source_time_count > 0 or normalized_event_count == 0
            else "REQUIRES_SOURCE_TIME_POLICY_VALIDATION"
        )
        core_pass = (
            report["sqlite_quick_check"] == "PASS"
            and report["schema_status"] == "PASS"
            and len(db_rows) == 6
            and integrity_fail == 0
            and integrity_pass == len(db_rows)
            and normalization_fail == 0
            and normalization_pass == len(db_rows)
            and not missing_pairs
        )
        report["content_integrity_and_normalization_status"] = "PASS" if core_pass else "FAIL"
        report["received_at_300_second_reference_status"] = (
            "PASS" if report["received_at_age_summary"]["all_rows_within_300_second_reference"] else "FAIL_OR_UNAVAILABLE"
        )
        report["decision_eligibility"] = "BLOCKED" if report["source_time_freshness_status"] == "UNVERIFIED_BLOCKED" or report["received_at_300_second_reference_status"] != "PASS" else "NOT_AUTHORIZED_BY_OFFLINE_AUDIT"
        report["audit_status"] = "READ_ONLY_AUDIT_COMPLETE"
        exit_code = 0 if core_pass else 12
    except Exception as exc:
        report["audit_status"] = "AUDIT_ERROR"
        report["error_type"] = type(exc).__name__
        exit_code = 12
except Exception as exc:
    report["audit_status"] = "AUDIT_ERROR"
    report["error_type"] = type(exc).__name__
    exit_code = 12
finally:
    if conn is not None:
        conn.close()

if report.get("manifest_status") == "PARSED":
    # Use exact key names independently; do not silently relabel completed_at as capture_completed_at.
    report["manifest_capture_completed_at_age_summary"] = report["manifest_timestamp_age_summaries"].get("capture_completed_at")
    report["manifest_completed_at_age_summary"] = report["manifest_timestamp_age_summaries"].get("completed_at")

report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

print("AUDIT_STATUS=" + str(report.get("audit_status")))
print("SQLITE_QUICK_CHECK=" + str(report.get("sqlite_quick_check")))
print("SCHEMA_STATUS=" + str(report.get("schema_status")))
print("MANIFEST_STATUS=" + str(report.get("manifest_status")))
print("RAW_ROWS_TARGETED=" + str(report.get("raw_rows_targeted")))
print("PAYLOAD_INTEGRITY_PASS=" + str(report.get("payload_integrity_pass")))
print("PAYLOAD_INTEGRITY_FAIL=" + str(report.get("payload_integrity_fail")))
print("NORMALIZATION_PASS=" + str(report.get("normalization_pass")))
print("NORMALIZATION_FAIL=" + str(report.get("normalization_fail")))
print("NORMALIZED_EVENT_COUNT=" + str(report.get("normalized_event_count")))
print("MISSING_SOURCE_TIME_EVENT_COUNT=" + str(report.get("missing_source_time_event_count")))
print("QUALITY_GATE_BLOCK_COUNT=" + str(report.get("quality_gate_block_count", 0)))
print("MARKET_ENDPOINT_PAIRS_FOUND=" + str(len(report.get("market_endpoint_pairs_found", []))))
print("MISSING_MARKET_ENDPOINT_PAIRS=" + str(len(report.get("missing_market_endpoint_pairs", []))))
print("RECEIVED_AT_300S_REFERENCE=" + str(report.get("received_at_300_second_reference_status", "UNAVAILABLE")))
print("SOURCE_TIME_FRESHNESS_STATUS=" + str(report.get("source_time_freshness_status", "UNAVAILABLE")))
print("DECISION_ELIGIBILITY=" + str(report.get("decision_eligibility", "BLOCKED")))
print("REPORT_JSON=" + str(REPORT_PATH))
sys.exit(exit_code if "exit_code" in locals() else 12)
'@

try {
    Start-Transcript -Path $TranscriptPath -ErrorAction Stop | Out-Null
    $TranscriptStarted = $true

    if (-not (Test-Path -LiteralPath $DbPath -PathType Leaf)) {
        throw 'DB_CANDIDATE_NOT_FOUND'
    }
    $DbItem = Get-Item -LiteralPath $DbPath -Force -ErrorAction Stop
    if (($DbItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'DB_CANDIDATE_IS_REPARSE_POINT'
    }
    if ([long]$DbItem.Length -ne $ExpectedDbLength) {
        throw 'DB_METADATA_SIZE_CHANGED_SINCE_INVENTORY'
    }
    if ($DbItem.LastWriteTimeUtc.ToFileTimeUtc() -ne $ExpectedDbLastWriteUtc.ToFileTimeUtc()) {
        throw 'DB_METADATA_LAST_WRITE_CHANGED_SINCE_INVENTORY'
    }
    if (-not (Test-Path -LiteralPath $SourceRoot -PathType Container)) {
        throw 'PINNED_SOURCE_CHECKOUT_NOT_FOUND'
    }

    $Head = (& git -C $SourceRoot rev-parse HEAD 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $Head -ne $ExpectedSourceHead) {
        throw 'PINNED_SOURCE_HEAD_MISMATCH'
    }
    $GitStatus = @(& git -C $SourceRoot status --porcelain --untracked-files=all 2>$null)
    if ($LASTEXITCODE -ne 0) {
        throw 'PINNED_SOURCE_STATUS_CHECK_FAILED'
    }
    if ($GitStatus.Count -gt 0) {
        throw 'PINNED_SOURCE_CHECKOUT_NOT_CLEAN'
    }
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        Write-Output 'MANIFEST_METADATA=NOT_FOUND; DB AUDIT WILL CONTINUE'
    }

    [System.IO.File]::WriteAllText($WorkerPath, $PythonWorker, [System.Text.UTF8Encoding]::new($false))
    $env:PYTHONPATH = Join-Path $SourceRoot '04_Core\src'
    Write-Output 'SOURCE_PIN_CHECK=PASS'
    Write-Output "SOURCE_HEAD=$Head"
    Write-Output 'SOURCE_CHECKOUT_STATUS=CLEAN'
    Write-Output 'DB_METADATA_MATCH=PASS'
    Write-Output "DB_LENGTH_BYTES=$($DbItem.Length)"
    Write-Output "DB_LAST_WRITE_UTC=$($DbItem.LastWriteTimeUtc.ToString('o'))"
    Write-Output 'NETWORK_REQUESTS=0'
    Write-Output 'CONSUMER_OR_POLLER_ACTIONS=0'
    Write-Output 'DB_MODE=READ_ONLY'
    Write-Output 'PRAGMA_QUERY_ONLY=ON'

    & python $WorkerPath $DbPath $ManifestPath $AuditJsonPath
    $PythonExitCode = $LASTEXITCODE
    Write-Output "PYTHON_EXIT_CODE=$PythonExitCode"

    if (Test-Path -LiteralPath $AuditJsonPath -PathType Leaf) {
        try {
            $Report = Get-Content -LiteralPath $AuditJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $Lines = @(
                'AI-Kiwoom-Gateway Issue #22 — bounded offline Raw DB audit'
                "AUDIT_STATUS=$($Report.audit_status)"
                "SQLITE_QUICK_CHECK=$($Report.sqlite_quick_check)"
                "SCHEMA_STATUS=$($Report.schema_status)"
                "MANIFEST_STATUS=$($Report.manifest_status)"
                "RAW_ROWS_TARGETED=$($Report.raw_rows_targeted)"
                "PAYLOAD_INTEGRITY_PASS=$($Report.payload_integrity_pass)"
                "PAYLOAD_INTEGRITY_FAIL=$($Report.payload_integrity_fail)"
                "NORMALIZATION_PASS=$($Report.normalization_pass)"
                "NORMALIZATION_FAIL=$($Report.normalization_fail)"
                "NORMALIZED_EVENT_COUNT=$($Report.normalized_event_count)"
                "MISSING_SOURCE_TIME_EVENT_COUNT=$($Report.missing_source_time_event_count)"
                "QUALITY_GATE_BLOCK_COUNT=$($Report.quality_gate_block_count)"
                "MANIFEST_CAPTURE_COMPLETED_AT_MAX_AGE_SEC=$($Report.manifest_capture_completed_at_age_summary.maximum_age_seconds)"
                "MANIFEST_COMPLETED_AT_MAX_AGE_SEC=$($Report.manifest_completed_at_age_summary.maximum_age_seconds)"
                "MARKET_ENDPOINT_PAIRS_FOUND=$(@($Report.market_endpoint_pairs_found).Count)"
                "MISSING_MARKET_ENDPOINT_PAIRS=$(@($Report.missing_market_endpoint_pairs).Count)"
                "RECEIVED_AT_300_SECOND_REFERENCE_STATUS=$($Report.received_at_300_second_reference_status)"
                "SOURCE_TIME_FRESHNESS_STATUS=$($Report.source_time_freshness_status)"
                "DECISION_ELIGIBILITY=$($Report.decision_eligibility)"
                "REPORT_JSON=$AuditJsonPath"
                'RAW ROW SUMMARY (allowlisted fields only):'
            )
            foreach ($Row in @($Report.rows)) {
                $Lines += ("SEQ={0}; ENDPOINT={1}; MARKET={2}; RECEIVED_AT_UTC={3}; AGE_SEC={4}; AGE_300S={5}; INTEGRITY={6}; NORMALIZATION={7}; EVENTS={8}; MISSING_SOURCE_TIME_EVENTS={9}" -f $Row.store_sequence, $Row.source_endpoint, $Row.derived_market, $Row.received_at_utc, $Row.received_at_age_seconds_at_audit, $Row.received_at_within_300_second_reference, $Row.payload_integrity, $Row.normalization, $Row.normalized_market_event_count, $Row.missing_or_unverified_source_time_event_count)
            }
            $Lines | Set-Content -LiteralPath $AuditTxtPath -Encoding UTF8
        }
        catch {
            Write-Output ("REPORT_SUMMARY_RENDER=FAILED; ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
        }
    }

    Write-Output "REPORT_ROOT=$ReportRoot"
    Write-Output "REPORT_JSON=$AuditJsonPath"
    Write-Output "REPORT_TXT=$AuditTxtPath"
    Write-Output "TRANSCRIPT=$TranscriptPath"
    if ($PythonExitCode -eq 0) {
        $ExitCode = 0
    } else {
        $ExitCode = $PythonExitCode
    }
}
catch {
    Write-Output 'AUDIT_STATUS=BLOCKED_PREFLIGHT_OR_SCRIPT_ERROR'
    Write-Output ("ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
    Write-Output "REPORT_ROOT=$ReportRoot"
    $ExitCode = 20
}
finally {
    $env:PYTHONPATH = $OldPythonPath
    if ($TranscriptStarted) {
        try { Stop-Transcript | Out-Null } catch { }
    }
}
Write-Output "EXIT_CODE=$ExitCode"
exit $ExitCode
