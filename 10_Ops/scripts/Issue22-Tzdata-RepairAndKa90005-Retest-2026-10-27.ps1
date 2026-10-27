# AI-Kiwoom-Gateway Issue #22 — isolated tzdata install + bounded ka90005 retest
# Authorized scope: create one new venv, install tzdata ONLY in that venv, verify ZoneInfo,
# then read only the two ka90005 rows in the approved Raw DB and invoke the pinned pure normalizer.
# No global pip install, source edits, DB writes/copies, network except package install,
# Provider/Production/OAuth calls, Consumer/Poller actions, cursor/checkpoint, or GitHub Actions.

$ErrorActionPreference = 'Stop'
$OutputBase = 'D:\chatgpr'
$BasePython = 'C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe'
$ExpectedBasePythonVersion = 'Python 3.12.10'
$DbPath = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\raw.sqlite3'
$ExpectedDbLength = [long]196608
$ExpectedDbLastWriteUtc = [datetime]::Parse('2026-10-26T00:49:58.0890270Z').ToUniversalTime()
$SourceRoot = 'D:\chatgpr\Issue22-RawCapture-NormalizerDryRun-20261025-224127-516216\source-pinned'
$ExpectedSourceHead = 'cc4d749c024caf7a659a876cbb8f28470c81b33b'
$OldPythonPath = $env:PYTHONPATH
$OldPythonHome = $env:PYTHONHOME
$OldPythonNoUserSite = $env:PYTHONNOUSERSITE
$OldPipRequireVenv = $env:PIP_REQUIRE_VIRTUALENV
$WorkerTempPath = $null
$TranscriptStarted = $false
$WorkerCleanupStatus = 'NOT_CREATED'
$ExitCode = 20
$VenvPython = $null
$RunRoot = $null
$ZoneProbeJson = $null
$AuditJson = $null
$PythonWorker = @'
from __future__ import annotations
import importlib.metadata
import importlib.util
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone

MODE = sys.argv[1]
TZ_NAME = "Asia/Seoul"
EXPECTED_CODE_ENUM = {"P00101", "P10102", "P001_NX01"}

def emit(key, value):
    print(f"{key}={value}")

def import_tzdata_probe():
    try:
        available = importlib.util.find_spec("tzdata") is not None
    except Exception:
        available = False
    try:
        version = importlib.metadata.version("tzdata")
    except importlib.metadata.PackageNotFoundError:
        version = "NOT_INSTALLED"
    except Exception as exc:
        version = "METADATA_ERROR_" + type(exc).__name__
    try:
        from zoneinfo import ZoneInfo, TZPATH
        tzpath_count = len(TZPATH)
        ZoneInfo(TZ_NAME)
        zone_ok = True
        zone_error_chain = []
    except Exception as exc:
        zone_ok = False
        tzpath_count = len(TZPATH) if "TZPATH" in locals() else -1
        chain = []
        seen = set()
        current = exc
        while current is not None and id(current) not in seen and len(chain) < 5:
            seen.add(id(current))
            chain.append(type(current).__name__)
            current = current.__cause__ or current.__context__
        zone_error_chain = chain
    return {
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "tzdata_module_available": available,
        "tzdata_distribution_version": version,
        "zoneinfo_tzpath_entry_count": tzpath_count,
        "asia_seoul_zoneinfo": "PASS" if zone_ok else "FAIL",
        "zoneinfo_exception_chain_types": ">".join(zone_error_chain) if zone_error_chain else "NONE",
    }

def print_probe(result, prefix=""):
    emit(prefix + "PYTHON_EXE_REPORTED", result["python_executable"])
    emit(prefix + "PYTHON_VERSION", result["python_version"])
    emit(prefix + "TZDATA_MODULE_AVAILABLE", str(result["tzdata_module_available"]))
    emit(prefix + "TZDATA_DISTRIBUTION_VERSION", result["tzdata_distribution_version"])
    emit(prefix + "ZONEINFO_TZPATH_ENTRY_COUNT", result["zoneinfo_tzpath_entry_count"])
    emit(prefix + "ASIA_SEOUL_ZONEINFO", result["asia_seoul_zoneinfo"])
    emit(prefix + "ZONEINFO_EXCEPTION_CHAIN_TYPES", result["zoneinfo_exception_chain_types"])

if MODE == "tzcheck":
    result = import_tzdata_probe()
    print_probe(result)
    emit("NETWORK_REQUESTS", "0")
    emit("PACKAGE_INSTALLS_FROM_WORKER", "0")
    emit("DB_ACCESSES", "0")
    emit("CONSUMER_OR_POLLER_ACTIONS", "0")
    emit("TZDATA_PROBE_STATUS", "PASS" if result["tzdata_module_available"] and result["asia_seoul_zoneinfo"] == "PASS" else "FAIL")
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        emit("TIMEZONE_PROBE_JSON_WRITTEN", "YES")
    sys.exit(0 if result["tzdata_module_available"] and result["asia_seoul_zoneinfo"] == "PASS" else 21)

if MODE != "audit":
    emit("AUDIT_STATUS", "INVALID_MODE")
    sys.exit(20)

DB_PATH = Path(sys.argv[2])
REPORT_PATH = Path(sys.argv[3])
report = {
    "task": "Issue22 isolated tzdata verification and two-row ka90005 retest",
    "observed_at_utc": datetime.now(timezone.utc).isoformat(),
    "python": import_tzdata_probe(),
    "database_metadata_prechecked_by_powershell": True,
    "source_pin_expected": "cc4d749c024caf7a659a876cbb8f28470c81b33b",
    "audit_scope": "Only rows where source_endpoint == ka90005; expected count exactly 2",
    "rows": [],
    "safety": {
        "sqlite_uri_mode_ro": True,
        "pragma_query_only_on": True,
        "database_write_attempted": False,
        "database_copy_attempted": False,
        "network_request_made_by_worker": False,
        "provider_or_oauth_called": False,
        "consumer_or_poller_started": False,
        "cursor_or_checkpoint_changed": False,
        "source_checkout_changed": False,
        "system_python_packages_changed": False,
        "only_tzdata_installed_in_new_venv": True
    }
}

def normalize_reason_code(exc):
    chain = []
    seen = set()
    current = exc
    while current is not None and id(current) not in seen and len(chain) < 5:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__
    names = [type(item).__name__ for item in chain]
    if "ZoneInfoNotFoundError" in names or "ModuleNotFoundError" in names:
        code = "TIMEZONE_DATA_LOOKUP_FAILED"
    elif any(isinstance(item, ValueError) and "unsupported ka90005 mrkt_tp" in str(item) for item in chain):
        code = "UNSUPPORTED_KA90005_MARKET_ENUM"
    elif any("request date must be YYYYMMDD" in str(item) for item in chain):
        code = "REQUEST_DATE_FORMAT_INVALID"
    elif any("cntr_tm must be HHMMSS" in str(item) for item in chain):
        code = "CNTR_TM_FORMAT_INVALID"
    elif any("invalid request date/cntr_tm combination" in str(item) for item in chain):
        code = "REQUEST_DATE_CNTR_TM_COMBINATION_INVALID"
    else:
        code = "OTHER_NORMALIZER_VALIDATION_FAILURE"
    return {
        "outer_exception_type": type(exc).__name__,
        "exception_chain_types": ">".join(names),
        "reason_code": code
    }

def supported_market_code(context):
    value = context.get("mrkt_tp") if isinstance(context, dict) else None
    if value is None:
        return "ABSENT"
    text = str(value).strip()
    if text in EXPECTED_CODE_ENUM or text in {"0", "1"}:
        return text
    return "OTHER_VALUE_REDACTED"

try:
    zone_result = import_tzdata_probe()
    if not zone_result["tzdata_module_available"] or zone_result["asia_seoul_zoneinfo"] != "PASS":
        report["audit_status"] = "BLOCKED_TIMEZONE_DATA_NOT_AVAILABLE"
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        emit("AUDIT_STATUS", report["audit_status"])
        sys.exit(21)

    from ai_kiwoom_gateway.consumer.market_rest_bridge import normalize_market_capture
    from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload

    db_uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"
    with sqlite3.connect(db_uri, uri=True, timeout=2.0) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        query_only = int(conn.execute("PRAGMA query_only").fetchone()[0])
        if query_only != 1:
            raise RuntimeError("QUERY_ONLY_NOT_ENABLED")
        rows = [dict(row) for row in conn.execute(
            """
            SELECT capture_id, store_sequence, collector_id, collector_sequence,
                   request_id, source_endpoint, received_at, request_context_json,
                   payload_raw, payload_sha256, payload_size_bytes, session_id,
                   payload_encoding, capture_fidelity, transport_status
            FROM raw_capture
            WHERE source_endpoint = 'ka90005'
            ORDER BY store_sequence ASC
            """
        ).fetchall()]

        if len(rows) != 2:
            report["audit_status"] = "TARGET_ROW_COUNT_MISMATCH"
            report["target_rows_found"] = len(rows)
            REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            emit("AUDIT_STATUS", report["audit_status"])
            emit("KA90005_ROWS_FOUND", len(rows))
            sys.exit(12)

        integrity_pass = 0
        integrity_fail = 0
        normalization_pass = 0
        normalization_fail = 0
        event_count_total = 0
        source_quality_counts = Counter()
        event_type_counts = Counter()

        for row in rows:
            item = {
                "store_sequence": int(row.get("store_sequence")),
                "source_endpoint": "ka90005",
                "market_code": "UNAVAILABLE",
                "payload_integrity": "NOT_RUN",
                "normalization": "NOT_RUN",
                "event_count": 0,
                "event_types": {},
                "source_time_quality_counts": {},
                "exception_types": "NONE",
                "reason_code": "NONE",
            }

            try:
                context_raw = row.get("request_context_json")
                if isinstance(context_raw, bytes):
                    context_raw = context_raw.decode("utf-8")
                context = json.loads(context_raw) if isinstance(context_raw, str) else context_raw
                item["market_code"] = supported_market_code(context)
            except Exception:
                item["market_code"] = "CONTEXT_INVALID_REDACTED"

            try:
                payload = row.get("payload_raw")
                if isinstance(payload, memoryview):
                    payload = payload.tobytes()
                if isinstance(payload, bytearray):
                    payload = bytes(payload)
                if not isinstance(payload, bytes):
                    raise ValueError("payload bytes type invalid")
                verify_raw_payload(
                    payload_raw=payload,
                    expected_sha256=str(row.get("payload_sha256", "")),
                    expected_size_bytes=int(row.get("payload_size_bytes", -1)),
                )
                item["payload_integrity"] = "PASS"
                integrity_pass += 1
            except Exception as exc:
                item["payload_integrity"] = "FAIL"
                item["exception_types"] = type(exc).__name__
                item["reason_code"] = "PAYLOAD_INTEGRITY_FAILED"
                integrity_fail += 1

            if item["payload_integrity"] == "PASS":
                try:
                    events = normalize_market_capture(row)
                    item["normalization"] = "PASS"
                    normalization_pass += 1
                    event_count_total += len(events)
                    event_types = Counter(str(event.get("event_type", "UNKNOWN")) for event in events)
                    qualities = Counter(str(event.get("source_time_quality", "UNKNOWN")) for event in events)
                    item["event_count"] = len(events)
                    item["event_types"] = dict(sorted(event_types.items()))
                    item["source_time_quality_counts"] = dict(sorted(qualities.items()))
                    source_quality_counts.update(qualities)
                    event_type_counts.update(event_types)
                except Exception as exc:
                    item["normalization"] = "FAIL"
                    details = normalize_reason_code(exc)
                    item["exception_types"] = details["exception_chain_types"]
                    item["reason_code"] = details["reason_code"]
                    normalization_fail += 1
            else:
                item["normalization"] = "SKIPPED_INTEGRITY_FAIL"
                normalization_fail += 1

            report["rows"].append(item)

    report["audit_status"] = "TWO_ROW_RETEST_COMPLETE"
    report["sqlite_query_only_confirmed"] = True
    report["target_rows_found"] = 2
    report["payload_integrity_pass"] = integrity_pass
    report["payload_integrity_fail"] = integrity_fail
    report["normalization_pass"] = normalization_pass
    report["normalization_fail"] = normalization_fail
    report["normalized_event_count"] = event_count_total
    report["source_time_quality_counts"] = dict(sorted(source_quality_counts.items()))
    report["event_type_counts"] = dict(sorted(event_type_counts.items()))
    report["freshness_decision"] = "NOT_EVALUATED_BY_THIS_TARGETED_RETEST"
    report["recovery_decision"] = "NOT_PROVEN"
    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    emit("AUDIT_STATUS", report["audit_status"])
    emit("TZDATA_DISTRIBUTION_VERSION", report["python"]["tzdata_distribution_version"])
    emit("ASIA_SEOUL_ZONEINFO", report["python"]["asia_seoul_zoneinfo"])
    emit("KA90005_ROWS_FOUND", report["target_rows_found"])
    emit("PAYLOAD_INTEGRITY_PASS", integrity_pass)
    emit("PAYLOAD_INTEGRITY_FAIL", integrity_fail)
    emit("NORMALIZATION_PASS", normalization_pass)
    emit("NORMALIZATION_FAIL", normalization_fail)
    emit("NORMALIZED_EVENT_COUNT", event_count_total)
    emit("SOURCE_TIME_QUALITY_COUNTS", json.dumps(report["source_time_quality_counts"], sort_keys=True))
    emit("FRESHNESS_DECISION", report["freshness_decision"])
    emit("RECOVERY_DECISION", report["recovery_decision"])
    for item in report["rows"]:
        emit(
            "ROW",
            "SEQ={}; MARKET_CODE={}; INTEGRITY={}; NORMALIZATION={}; EVENTS={}; ERROR_TYPES={}; REASON_CODE={}".format(
                item["store_sequence"], item["market_code"], item["payload_integrity"],
                item["normalization"], item["event_count"], item["exception_types"], item["reason_code"]
            )
        )
    emit("REPORT_JSON", str(REPORT_PATH))
    emit("NETWORK_REQUESTS_BY_WORKER", "0")
    emit("CONSUMER_OR_POLLER_ACTIONS", "0")
    emit("DB_WRITE_OR_COPY", "0")
    sys.exit(0 if integrity_fail == 0 and normalization_fail == 0 else 12)
except SystemExit:
    raise
except Exception as exc:
    report["audit_status"] = "READ_ONLY_RETEST_ERROR"
    report["error_type"] = type(exc).__name__
    report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    emit("AUDIT_STATUS", report["audit_status"])
    emit("ERROR_TYPE", type(exc).__name__)
    sys.exit(12)
'@

function Assert-PinnedInputs {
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
    return $DbItem
}

try {
    if (-not (Test-Path -LiteralPath $OutputBase -PathType Container)) { throw 'OUTPUT_ROOT_NOT_FOUND' }
    $OutputBaseItem = Get-Item -LiteralPath $OutputBase -Force
    if (($OutputBaseItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'OUTPUT_ROOT_IS_REPARSE_POINT' }
    if (-not (Test-Path -LiteralPath $BasePython -PathType Leaf)) { throw 'EXPECTED_BASE_PYTHON_NOT_FOUND' }
    $BaseVersion = (& $BasePython --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $BaseVersion -ne $ExpectedBasePythonVersion) { throw 'BASE_PYTHON_VERSION_MISMATCH' }

    $InitialDbItem = Assert-PinnedInputs
    $RunId = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), ([guid]::NewGuid().ToString('N').Substring(0, 8))
    $RunRoot = Join-Path $OutputBase ("Issue22-Tzdata-Verification-" + $RunId)
    if (Test-Path -LiteralPath $RunRoot) { throw 'RUN_DIRECTORY_COLLISION' }
    New-Item -ItemType Directory -Path $RunRoot -ErrorAction Stop | Out-Null
    $VenvPath = Join-Path $RunRoot 'venv'
    $VenvPython = Join-Path $VenvPath 'Scripts\python.exe'
    $TranscriptPath = Join-Path $RunRoot 'transcript.txt'
    $ZoneProbeJson = Join-Path $RunRoot 'timezone-probe.json'
    $AuditJson = Join-Path $RunRoot 'ka90005-retest-report.json'

    Start-Transcript -Path $TranscriptPath -ErrorAction Stop | Out-Null
    $TranscriptStarted = $true

    Write-Output 'SCRIPT_VERSION=ISOLATED_TZDATA_REPAIR_AND_TWO_ROW_RETEST'
    Write-Output "BASE_PYTHON=$BasePython"
    Write-Output "BASE_PYTHON_VERSION=$BaseVersion"
    Write-Output "SOURCE_HEAD=$ExpectedSourceHead"
    Write-Output "DB_LENGTH_BYTES=$($InitialDbItem.Length)"
    Write-Output "DB_LAST_WRITE_UTC=$($InitialDbItem.LastWriteTimeUtc.ToString('o'))"
    Write-Output 'SYSTEM_PYTHON_PACKAGE_CHANGES=0'
    Write-Output 'PACKAGE_INSTALL_SCOPE=NEW_VENV_ONLY'
    Write-Output "RUN_ROOT=$RunRoot"

    # Keep ambient Python path/home/site settings out of venv creation, pip, and the timezone probe.
    $env:PYTHONPATH = $null
    $env:PYTHONHOME = $null
    $env:PYTHONNOUSERSITE = '1'
    $VenvOutput = & $BasePython -m venv $VenvPath 2>&1 | Out-String
    $VenvExitCode = $LASTEXITCODE
    if ($VenvExitCode -ne 0 -or -not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) { throw 'VIRTUAL_ENV_CREATION_FAILED' }
    Write-Output 'VENV_CREATION=PASS'
    Write-Output "VENV_PYTHON=$VenvPython"

    $env:PIP_REQUIRE_VIRTUALENV = 'true'
    $InstallOutput = & $VenvPython -m pip install --disable-pip-version-check --no-input --no-cache-dir --no-deps --only-binary=:all: tzdata 2>&1 | Out-String
    $InstallExitCode = $LASTEXITCODE
    if ($InstallExitCode -ne 0) {
        $InstallFailureClass = 'UNKNOWN_INSTALL_FAILURE'
        if ($InstallOutput -match '(?i)No matching distribution|Could not find a version') {
            $InstallFailureClass = 'PACKAGE_NOT_AVAILABLE_FROM_CONFIGURED_INDEX'
        } elseif ($InstallOutput -match '(?i)CERTIFICATE_VERIFY_FAILED|SSL:|certificate verify failed') {
            $InstallFailureClass = 'TLS_CERTIFICATE_OR_TRUST_FAILURE'
        } elseif ($InstallOutput -match '(?i)401 Unauthorized|403 Forbidden|authentication required|credentials') {
            $InstallFailureClass = 'PACKAGE_INDEX_AUTHORIZATION_FAILURE'
        } elseif ($InstallOutput -match '(?i)proxy|timed out|connection refused|temporary failure|name or service not known|network is unreachable') {
            $InstallFailureClass = 'NETWORK_OR_PROXY_FAILURE'
        }
        Write-Output 'TZDATA_INSTALL=FAIL'
        Write-Output "TZDATA_INSTALL_EXIT_CODE=$InstallExitCode"
        Write-Output "TZDATA_INSTALL_FAILURE_CLASS=$InstallFailureClass"
        throw 'TZDATA_INSTALL_FAILED_IN_NEW_VENV'
    }
    Write-Output 'TZDATA_INSTALL=PASS'
    Write-Output 'TZDATA_INSTALL_SCOPE=ONLY_TZDATA_NO_DEPENDENCIES'

    $WorkerTempPath = Join-Path $env:TEMP ("Issue22-Tzdata-Retest-" + [guid]::NewGuid().ToString('N') + ".py")
    if (Test-Path -LiteralPath $WorkerTempPath) { throw 'TEMP_WORKER_PATH_COLLISION' }
    [System.IO.File]::WriteAllText($WorkerTempPath, $PythonWorker, [System.Text.UTF8Encoding]::new($false))
    $WorkerCleanupStatus = 'CREATED_PENDING_CLEANUP'

    & $VenvPython $WorkerTempPath tzcheck $ZoneProbeJson
    $ZoneExitCode = $LASTEXITCODE
    Write-Output "TZDATA_PROBE_EXIT_CODE=$ZoneExitCode"
    if ($ZoneExitCode -ne 0) { throw 'ASIA_SEOUL_TIMEZONE_CHECK_FAILED' }

    # Recheck DB identity and the pinned checkout immediately before the only DB read.
    $DbItem = Assert-PinnedInputs
    Write-Output 'PRE_DB_METADATA_AND_SOURCE_PIN_RECHECK=PASS'
    $env:PYTHONPATH = Join-Path $SourceRoot '04_Core\src'
    & $VenvPython $WorkerTempPath audit $DbPath $AuditJson
    $AuditExitCode = $LASTEXITCODE
    Write-Output "TARGETED_RETEST_PYTHON_EXIT_CODE=$AuditExitCode"
    $ExitCode = $AuditExitCode

    if (Test-Path -LiteralPath $AuditJson -PathType Leaf) {
        try {
            $Audit = Get-Content -LiteralPath $AuditJson -Raw -Encoding UTF8 | ConvertFrom-Json
            Write-Output "TARGETED_RETEST_STATUS=$($Audit.audit_status)"
            Write-Output "PAYLOAD_INTEGRITY_PASS=$($Audit.payload_integrity_pass)"
            Write-Output "PAYLOAD_INTEGRITY_FAIL=$($Audit.payload_integrity_fail)"
            Write-Output "NORMALIZATION_PASS=$($Audit.normalization_pass)"
            Write-Output "NORMALIZATION_FAIL=$($Audit.normalization_fail)"
            Write-Output "NORMALIZED_EVENT_COUNT=$($Audit.normalized_event_count)"
            Write-Output "FRESHNESS_DECISION=$($Audit.freshness_decision)"
            Write-Output "RECOVERY_DECISION=$($Audit.recovery_decision)"
        }
        catch {
            Write-Output ("REPORT_READBACK_STATUS=FAILED; ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
            if ($ExitCode -eq 0) { $ExitCode = 12 }
        }
    }
    Write-Output 'NETWORK_REQUESTS_OUTSIDE_PACKAGE_INSTALL=0'
    Write-Output 'PROVIDER_OR_OAUTH_CALLS=0'
    Write-Output 'CONSUMER_OR_POLLER_ACTIONS=0'
    Write-Output 'DB_WRITE_OR_COPY=0'
}
catch {
    Write-Output 'RUN_STATUS=BLOCKED_OR_FAILED'
    Write-Output ("ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
    if ($ExitCode -eq 0) { $ExitCode = 12 }
}
finally {
    $env:PYTHONPATH = $OldPythonPath
    $env:PYTHONHOME = $OldPythonHome
    $env:PYTHONNOUSERSITE = $OldPythonNoUserSite
    $env:PIP_REQUIRE_VIRTUALENV = $OldPipRequireVenv
    if ($WorkerTempPath -and (Test-Path -LiteralPath $WorkerTempPath -PathType Leaf)) {
        try {
            Remove-Item -LiteralPath $WorkerTempPath -Force -ErrorAction Stop
            $WorkerCleanupStatus = 'REMOVED'
        }
        catch {
            $WorkerCleanupStatus = 'CLEANUP_FAILED'
            $ExitCode = 12
            Write-Output ("TEMP_WORKER_CLEANUP_ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
        }
    } elseif ($WorkerCleanupStatus -eq 'CREATED_PENDING_CLEANUP') {
        $WorkerCleanupStatus = 'NOT_FOUND_AFTER_EXECUTION'
    }
    if ($TranscriptStarted) {
        try { Stop-Transcript | Out-Null } catch { }
    }
}
Write-Output "TEMP_WORKER_CLEANUP=$WorkerCleanupStatus"
Write-Output "RUN_ROOT=$RunRoot"
Write-Output "TRANSCRIPT=$TranscriptPath"
Write-Output "TIMEZONE_PROBE_JSON=$ZoneProbeJson"
Write-Output "TARGETED_RETEST_JSON=$AuditJson"
Write-Output "EXIT_CODE=$ExitCode"
exit $ExitCode
