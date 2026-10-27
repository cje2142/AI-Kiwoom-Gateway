# AI-Kiwoom-Gateway Issue #22 — narrowly scoped ka90005 read-only diagnosis v2
# Unique filename to avoid accidentally rerunning the older python -c copy.
# Reads only the two already-audited ka90005 rows from the exact approved Raw DB.
# Prints only allowlisted market-code values, validation categories, and exception types.
# No DB writes/copy, report files, network, Provider/OAuth, Consumer/Poller, cursor, or config operations.

$ErrorActionPreference = 'Stop'
$DbPath = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\raw.sqlite3'
$ExpectedDbLength = [long]196608
$ExpectedDbLastWriteUtc = [datetime]::Parse('2026-10-26T00:49:58.0890270Z').ToUniversalTime()
$SourceRoot = 'D:\chatgpr\Issue22-RawCapture-NormalizerDryRun-20261025-224127-516216\source-pinned'
$ExpectedSourceHead = 'cc4d749c024caf7a659a876cbb8f28470c81b33b'
$OldPythonPath = $env:PYTHONPATH
$WorkerTempPath = $null
$PythonExitCode = 20
$WorkerCleanupStatus = 'NOT_CREATED'
$PythonWorker = @'
from __future__ import annotations
import json
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(sys.argv[1])
EXPECTED_CODES = {"P00101", "P10102", "P001_NX01"}

def safe_code(value):
    if value is None:
        return "ABSENT"
    if not isinstance(value, (str, int)):
        return "OTHER_TYPE_REDACTED"
    code = str(value).strip()
    if code in EXPECTED_CODES or code in {"0", "1"}:
        return code
    return "OTHER_VALUE_REDACTED"

def reason_code(exc):
    message = str(exc).casefold()
    if "unsupported ka90005 mrkt_tp" in message:
        return "UNSUPPORTED_KA90005_MARKET_ENUM"
    if "request date must be yyyymmdd" in message:
        return "REQUEST_DATE_FORMAT_INVALID"
    if "cntr_tm must be hhmmss" in message:
        return "CNTR_TM_FORMAT_INVALID"
    if "invalid request date/cntr_tm combination" in message:
        return "REQUEST_DATE_CNTR_TM_COMBINATION_INVALID"
    if "prm_trde_trnsn" in message:
        return "PROGRAM_TRADING_ROWS_INVALID_OR_MISSING"
    if "return_code" in message:
        return "PROVIDER_RETURN_CODE_REJECTED"
    if "request_context_json" in message:
        return "REQUEST_CONTEXT_INVALID_OR_MISSING"
    if "payload" in message:
        return "PAYLOAD_SHAPE_OR_CONTENT_INVALID"
    if "candidate market" in message:
        return "NORMALIZED_CANDIDATE_MARKET_NOT_ALLOWED"
    if "lineage" in message or "required" in message:
        return "REQUIRED_CAPTURE_LINEAGE_INVALID"
    return "OTHER_NORMALIZER_VALIDATION_FAILURE"

def describe_error(exc):
    chain = []
    current = exc
    seen = set()
    while current is not None and id(current) not in seen and len(chain) < 5:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__
    root = chain[-1]
    # Do not print any exception text or raw input; only exception class names and a category.
    return {
        "outer_exception_type": type(exc).__name__,
        "root_exception_type": type(root).__name__,
        "reason_code": reason_code(root),
        "exception_chain_types": ">".join(type(item).__name__ for item in chain),
    }

try:
    from ai_kiwoom_gateway.consumer.market_rest_bridge import normalize_market_capture
    from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload
except Exception as exc:
    print("DIAG_STATUS=SOURCE_IMPORT_BLOCKED")
    print("ERROR_TYPE=" + type(exc).__name__)
    sys.exit(20)

conn = None
try:
    db_uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"
    conn = sqlite3.connect(db_uri, uri=True, timeout=2.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    mode = int(conn.execute("PRAGMA query_only").fetchone()[0])
    if mode != 1:
        raise RuntimeError("QUERY_ONLY_NOT_ENABLED")

    query = """
        SELECT capture_id, store_sequence, collector_id, collector_sequence,
               request_id, source_endpoint, received_at, request_context_json,
               payload_raw, payload_sha256, payload_size_bytes, session_id,
               payload_encoding, capture_fidelity, transport_status
        FROM raw_capture
        WHERE source_endpoint = 'ka90005'
        ORDER BY store_sequence ASC
    """
    rows = [dict(row) for row in conn.execute(query).fetchall()]
    if len(rows) != 2:
        print("DIAG_STATUS=TARGET_ROW_COUNT_MISMATCH")
        print("KA90005_ROWS_FOUND=" + str(len(rows)))
        sys.exit(12)

    print("DIAG_MODE=EXACT_DB_TWO_KA90005_ROWS_READ_ONLY")
    print("DB_MODE=READ_ONLY")
    print("PRAGMA_QUERY_ONLY=ON")
    print("NETWORK_REQUESTS=0")
    print("CONSUMER_OR_POLLER_ACTIONS=0")
    print("DB_WRITE_OR_COPY=0")
    print("REPORT_OR_EVIDENCE_FILES_WRITTEN=0")
    print("KA90005_ROWS_FOUND=2")
    pass_count = 0
    fail_count = 0

    for row in rows:
        sequence = int(row["store_sequence"])
        context = {}
        context_status = "INVALID"
        try:
            raw_context = row["request_context_json"]
            if isinstance(raw_context, bytes):
                raw_context = raw_context.decode("utf-8")
            context = json.loads(raw_context) if isinstance(raw_context, str) else raw_context
            if isinstance(context, dict):
                context_status = "OBJECT"
            else:
                context = {}
                context_status = "NOT_OBJECT"
        except Exception:
            context = {}
            context_status = "INVALID_JSON"

        mrkt_tp = context.get("mrkt_tp")
        code_status = "SUPPORTED_BY_KA90005_ENUM" if isinstance(mrkt_tp, (str, int)) and str(mrkt_tp).strip() in EXPECTED_CODES else (
            "MISSING" if mrkt_tp is None else "UNSUPPORTED_BY_KA90005_ENUM"
        )
        date_value = context.get("date")
        date_status = "YYYYMMDD_SHAPE_VALID" if isinstance(date_value, str) and len(date_value) == 8 and date_value.isdigit() else "INVALID_OR_ABSENT"
        amount_mode = context.get("amt_qty_tp")
        amount_mode_status = "VALID_0_OR_1" if str(amount_mode) in {"0", "1"} else ("ABSENT" if amount_mode is None else "OTHER_OR_INVALID")

        integrity_status = "PASS"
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
        except Exception as exc:
            integrity_status = "FAIL"
            integrity_type = type(exc).__name__
        else:
            integrity_type = "NONE"

        normalization = "NOT_RUN"
        err = None
        if integrity_status == "PASS":
            try:
                normalize_market_capture(row)
                normalization = "PASS"
            except Exception as exc:
                normalization = "FAIL"
                err = describe_error(exc)
        else:
            normalization = "SKIPPED_INTEGRITY_FAIL"

        if integrity_status == "PASS" and normalization == "PASS":
            pass_count += 1
        else:
            fail_count += 1

        print(
            "ROW: SEQ={seq}; ENDPOINT=ka90005; CONTEXT={ctx}; "
            "MRKT_TP={code}; MRKT_TP_ENUM_STATUS={code_status}; "
            "REQUEST_DATE_STATUS={date_status}; AMT_QTY_TP_STATUS={amt}; "
            "PAYLOAD_INTEGRITY={integrity}; INTEGRITY_ERROR_TYPE={integrity_type}; "
            "NORMALIZATION={normalization}; NORMALIZATION_OUTER_TYPE={outer}; "
            "NORMALIZATION_ROOT_TYPE={root}; NORMALIZATION_REASON_CODE={reason}; "
            "EXCEPTION_CHAIN_TYPES={chain}".format(
                seq=sequence,
                ctx=context_status,
                code=safe_code(mrkt_tp),
                code_status=code_status,
                date_status=date_status,
                amt=amount_mode_status,
                integrity=integrity_status,
                integrity_type=integrity_type,
                normalization=normalization,
                outer=err["outer_exception_type"] if err else "NONE",
                root=err["root_exception_type"] if err else "NONE",
                reason=err["reason_code"] if err else "NONE",
                chain=err["exception_chain_types"] if err else "NONE",
            )
        )

    print("DIAG_PASS_COUNT=" + str(pass_count))
    print("DIAG_FAIL_COUNT=" + str(fail_count))
    print("TRIAGE_STATUS=TARGETED_READ_ONLY_DIAG_COMPLETE")
    print("NOTE=EXIT_0_MEANS_DIAGNOSTIC_COMPLETED_NOT_AUDIT_PASS_OR_RECOVERY")
    # Invalid inputs can be a useful diagnosis; the script exit reports execution, not data eligibility.
    sys.exit(0)
except SystemExit:
    raise
except Exception as exc:
    print("DIAG_STATUS=READ_ONLY_DIAG_ERROR")
    print("ERROR_TYPE=" + type(exc).__name__)
    sys.exit(12)
finally:
    if conn is not None:
        conn.close()
'@

try {
    if (-not (Test-Path -LiteralPath $DbPath -PathType Leaf)) { throw 'DB_CANDIDATE_NOT_FOUND' }
    $DbItem = Get-Item -LiteralPath $DbPath -Force
    if (($DbItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'DB_CANDIDATE_IS_REPARSE_POINT' }
    if ([long]$DbItem.Length -ne $ExpectedDbLength) { throw 'DB_METADATA_SIZE_CHANGED' }
    if ($DbItem.LastWriteTimeUtc.ToFileTimeUtc() -ne $ExpectedDbLastWriteUtc.ToFileTimeUtc()) { throw 'DB_METADATA_LAST_WRITE_CHANGED' }
    if (-not (Test-Path -LiteralPath $SourceRoot -PathType Container)) { throw 'PINNED_SOURCE_CHECKOUT_NOT_FOUND' }

    $Head = (& git -C $SourceRoot rev-parse HEAD 2>$null | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $Head -ne $ExpectedSourceHead) { throw 'PINNED_SOURCE_HEAD_MISMATCH' }
    $GitStatus = @(& git -C $SourceRoot status --porcelain --untracked-files=all 2>$null)
    if ($LASTEXITCODE -ne 0) { throw 'PINNED_SOURCE_STATUS_CHECK_FAILED' }
    if ($GitStatus.Count -gt 0) { throw 'PINNED_SOURCE_CHECKOUT_NOT_CLEAN' }

    $WorkerTempPath = Join-Path $env:TEMP ("Issue22-Ka90005-Diagnosis-" + [guid]::NewGuid().ToString('N') + ".py")
    if (Test-Path -LiteralPath $WorkerTempPath) { throw 'TEMP_WORKER_PATH_COLLISION' }
    [System.IO.File]::WriteAllText($WorkerTempPath, $PythonWorker, [System.Text.UTF8Encoding]::new($false))
    $WorkerCleanupStatus = 'CREATED_PENDING_CLEANUP'
    $env:PYTHONPATH = Join-Path $SourceRoot '04_Core\src'

    Write-Output 'SOURCE_PIN_CHECK=PASS'
    Write-Output "SOURCE_HEAD=$Head"
    Write-Output 'SOURCE_CHECKOUT_STATUS=CLEAN'
    Write-Output 'DB_METADATA_MATCH=PASS'
    Write-Output 'READ_SCOPE=ONLY_TWO_KA90005_ROWS'
    Write-Output 'REPORT_OR_EVIDENCE_FILES_WRITTEN=0'
    Write-Output 'TEMP_WORKER_FILE=CREATED_FOR_EXECUTION'
    Write-Output 'NETWORK_REQUESTS=0'
    Write-Output 'CONSUMER_OR_POLLER_ACTIONS=0'
    & python $WorkerTempPath $DbPath
    $PythonExitCode = $LASTEXITCODE
}
catch {
    Write-Output 'DIAG_STATUS=BLOCKED_PREFLIGHT_OR_SCRIPT_ERROR'
    Write-Output ("ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
    $PythonExitCode = 20
}
finally {
    if ($WorkerTempPath -and (Test-Path -LiteralPath $WorkerTempPath -PathType Leaf)) {
        try {
            Remove-Item -LiteralPath $WorkerTempPath -Force -ErrorAction Stop
            $WorkerCleanupStatus = 'REMOVED'
        }
        catch {
            $WorkerCleanupStatus = 'CLEANUP_FAILED'
            $PythonExitCode = 12
            Write-Output ("TEMP_WORKER_CLEANUP_ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
        }
    } elseif ($WorkerCleanupStatus -eq 'CREATED_PENDING_CLEANUP') {
        $WorkerCleanupStatus = 'NOT_FOUND_AFTER_EXECUTION'
    }
    $env:PYTHONPATH = $OldPythonPath
}
Write-Output "TEMP_WORKER_CLEANUP=$WorkerCleanupStatus"
Write-Output "PYTHON_EXIT_CODE=$PythonExitCode"
exit $PythonExitCode
