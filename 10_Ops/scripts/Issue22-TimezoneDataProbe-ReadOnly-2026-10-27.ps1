# AI-Kiwoom-Gateway Issue #22 — read-only Python timezone-data probe
# Checks only the Python interpreter invoked by python; no DB, repo checkout, or runtime access.
# Does not install packages, use network, or write reports. Embedded worker is deleted in finally.

$ErrorActionPreference = 'Stop'
$WorkerTempPath = $null
$PythonExitCode = 20
$WorkerCleanupStatus = 'NOT_CREATED'
$PythonWorker = @'
from __future__ import annotations
import importlib.metadata
import importlib.util
import sys

print("PROBE_MODE=PYTHON_TIMEZONE_DEPENDENCY_READ_ONLY")
print("PYTHON_EXE_REPORTED=" + sys.executable)
print("PYTHON_VERSION=" + sys.version.split()[0])

try:
    spec = importlib.util.find_spec("tzdata")
    module_available = spec is not None
except Exception as exc:
    module_available = False
    print("TZDATA_MODULE_PROBE_ERROR_TYPE=" + type(exc).__name__)
print("TZDATA_MODULE_AVAILABLE=" + str(module_available))

try:
    version = importlib.metadata.version("tzdata")
except importlib.metadata.PackageNotFoundError:
    version = "NOT_INSTALLED"
except Exception as exc:
    version = "METADATA_ERROR_" + type(exc).__name__
print("TZDATA_DISTRIBUTION_VERSION=" + version)

try:
    from zoneinfo import ZoneInfo, TZPATH
    print("ZONEINFO_MODULE=AVAILABLE")
    print("ZONEINFO_TZPATH_ENTRY_COUNT=" + str(len(TZPATH)))
    try:
        ZoneInfo("Asia/Seoul")
        print("ASIA_SEOUL_ZONEINFO=PASS")
    except Exception as exc:
        chain = []
        seen = set()
        current = exc
        while current is not None and id(current) not in seen and len(chain) < 5:
            seen.add(id(current))
            chain.append(type(current).__name__)
            current = current.__cause__ or current.__context__
        print("ASIA_SEOUL_ZONEINFO=FAIL")
        print("ZONEINFO_EXCEPTION_CHAIN_TYPES=" + ">".join(chain))
except Exception as exc:
    print("ZONEINFO_MODULE=IMPORT_FAILED")
    print("ZONEINFO_MODULE_ERROR_TYPE=" + type(exc).__name__)

print("NETWORK_REQUESTS=0")
print("PACKAGE_INSTALLS=0")
print("DB_ACCESSES=0")
print("CONSUMER_OR_POLLER_ACTIONS=0")
print("PROBE_STATUS=COMPLETE")
print("NOTE=PROBE_COMPLETION_IS_NOT_A_DEPENDENCY_PASS")
'@

try {
    $WorkerTempPath = Join-Path $env:TEMP ("Issue22-TimezoneDataProbe-" + [guid]::NewGuid().ToString('N') + ".py")
    if (Test-Path -LiteralPath $WorkerTempPath) { throw 'TEMP_WORKER_PATH_COLLISION' }
    [System.IO.File]::WriteAllText($WorkerTempPath, $PythonWorker, [System.Text.UTF8Encoding]::new($false))
    $WorkerCleanupStatus = 'CREATED_PENDING_CLEANUP'

    Write-Output 'PROBE_LAUNCH=TEMP_PYTHON_FILE'
    Write-Output 'NETWORK_REQUESTS=0'
    Write-Output 'PACKAGE_INSTALLS=0'
    Write-Output 'DB_ACCESSES=0'
    Write-Output 'CONSUMER_OR_POLLER_ACTIONS=0'
    & python $WorkerTempPath
    $PythonExitCode = $LASTEXITCODE
}
catch {
    Write-Output 'PROBE_STATUS=BLOCKED_OR_SCRIPT_ERROR'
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
}
Write-Output "TEMP_WORKER_CLEANUP=$WorkerCleanupStatus"
Write-Output "PROBE_PROCESS_EXIT_CODE=$PythonExitCode"
exit $PythonExitCode
