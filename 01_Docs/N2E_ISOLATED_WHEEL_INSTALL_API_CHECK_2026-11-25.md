# N2-E Isolated Wheel Install & API Verification Work Order
Date: 2026-11-25
Approval: Operator explicitly approved the limited isolated installation scope in PR #124.

## Approved artifacts (exact files only)
Wheelhouse: `D:\approved-wheelhouse\n2e\2026-11-25`

1. `apsw-3.54.1.0-cp313-cp313-win_amd64.whl`
   SHA-256: `bc52014cb621a8d37830f2a8075eaacd9d272c10d12559b3c782670b6a59a140`
2. `cryptography-50.0.2-cp311-abi3-win_amd64.whl`
   SHA-256: `7afa5a6602a9f29af1f3a2965f831bae7c9d5d597b7cbb716d41ab3b7d89879c`

The operator previously reported both files' official PyPI hashes and byte sizes matched local files. PyPI `provenance` JSON field was `null` for both; do not claim attested provenance. Recalculate hashes before install.

## Strict scope
Create a disposable venv outside the repository and outside all Gateway/runtime environments, e.g.:
`D:\approved-wheelhouse\n2e\2026-11-25\venv-api-check`

Install only the two exact local wheel paths with:
- `--no-index`
- `--no-deps`
- no package name-based resolver downloads
- no upgrade of pip
- no network access

Do not access or modify the repository, Gateway processes, operational DB/WAL/SHM, runtime_data, credentials, Credential Manager, Kiwoom APIs, Production capture, or Actions. Do not run repository tests. Do not generate signing keys. Do not change source.

## Procedure (PowerShell)
Use the already-confirmed exact CPython 3.13.15 executable path from the operator's local report. Do not assume `py` launcher availability. Replace the placeholder below with the exact confirmed executable path.

```powershell
$ErrorActionPreference = 'Stop'
$Python = 'FULL_PATH_TO_CONFIRMED_PYTHON31315\python.exe'
$Wheelhouse = 'D:\approved-wheelhouse\n2e\2026-11-25'
$Apsw = Join-Path $Wheelhouse 'apsw-3.54.1.0-cp313-cp313-win_amd64.whl'
$Crypto = Join-Path $Wheelhouse 'cryptography-50.0.2-cp311-abi3-win_amd64.whl'
$Venv = Join-Path $Wheelhouse 'venv-api-check'

# 1) Reconfirm target interpreter and exact local artifacts.
& $Python -c "import sys,platform,struct,sysconfig; print(sys.executable); print(sys.version); print(sys.implementation.name); print(platform.machine()); print(struct.calcsize('P')*8); print(sysconfig.get_platform()); print(sys.implementation.cache_tag)"
if ($LASTEXITCODE -ne 0) { throw 'Python identity check failed; STOP' }

$Expected = @{
  $Apsw = 'bc52014cb621a8d37830f2a8075eaacd9d272c10d12559b3c782670b6a59a140'
  $Crypto = '7afa5a6602a9f29af1f3a2965f831bae7c9d5d597b7cbb716d41ab3b7d89879c'
}
foreach ($File in @($Apsw,$Crypto)) {
  if (-not (Test-Path -LiteralPath $File -PathType Leaf)) { throw "Missing wheel: $File; STOP" }
  $Actual = (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($Actual -ne $Expected[$File]) { throw "SHA256 mismatch: $File; STOP" }
}
if ((Get-Item -LiteralPath $Apsw).Length -ne 3352838) { throw 'APSW size mismatch; STOP' }
if ((Get-Item -LiteralPath $Crypto).Length -ne 3824692) { throw 'cryptography size mismatch; STOP' }

# 2) Create a disposable venv outside the repository.
if (Test-Path -LiteralPath $Venv) { throw "Venv already exists; do not overwrite: $Venv" }
& $Python -m venv $Venv
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed; STOP' }
$VenvPython = Join-Path $Venv 'Scripts\python.exe'

# 3) Install exact local artifacts only. No index and no dependency resolution.
& $VenvPython -m pip install --no-index --no-deps $Apsw $Crypto
if ($LASTEXITCODE -ne 0) { throw 'Offline install failed. Do not fetch dependencies; STOP and report missing requirement.' }

# 4) Capture versions and only documented API surface presence.
@'
import sys, platform, struct, sysconfig
import apsw, cryptography
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

print("python_executable=", sys.executable)
print("python_version=", sys.version)
print("implementation=", sys.implementation.name)
print("machine=", platform.machine())
print("bits=", struct.calcsize("P") * 8)
print("platform=", sysconfig.get_platform())
print("apsw_version=", apsw.apswversion())
print("apsw_sqlite_version=", apsw.sqlitelibversion())
print("cryptography_version=", cryptography.__version__)
print("apsw_Connection_file_control=", hasattr(apsw.Connection, "file_control"))
print("apsw_Connection_sqlite3_pointer=", hasattr(apsw.Connection, "sqlite3_pointer"))
print("ed25519_PrivateKey_generate=", hasattr(ed25519.Ed25519PrivateKey, "generate"))
print("ed25519_PublicKey_verify=", hasattr(ed25519.Ed25519PublicKey, "verify"))
'@ | Set-Content -LiteralPath (Join-Path $Wheelhouse 'api_smoke_check.py') -Encoding UTF8
& $VenvPython (Join-Path $Wheelhouse 'api_smoke_check.py')
if ($LASTEXITCODE -ne 0) { throw 'API import/smoke check failed; STOP and report. Do not install anything else.' }

# 5) Capture pip inventory from this venv only.
& $VenvPython -m pip list --format=freeze
```

## API compatibility acceptance
- The install/import succeeds for CPython 3.13.15 / Windows AMD64.
- APSW exposes documented `Connection.file_control` and `Connection.sqlite3_pointer` methods.
- cryptography exposes Ed25519 key generation and public-key verify APIs.
- Record exact APSW/SQLite/cryptography versions.
- The API smoke check must not open any project/operational database, start any process, or create a signing key. It only checks symbol presence and imports.

Important: this check only establishes package installation and API surface availability. It does NOT prove that the current Writer and Consumer use APSW, that an identity query is bound to either existing SQLite connection, or that the signed manifest design is secure/implemented. No temporary or production key is generated in this step.

## Failure handling
If the venv cannot be created, hash verification fails, package installation fails due to missing dependencies, imports fail, or documented methods are absent:
- Stop immediately.
- Do not access network package indexes.
- Do not install any additional dependency.
- Do not change application code.
- Report exact failure and retain the evidence.

## Required report
Record:
- Exact interpreter path and identity
- Both wheel filenames, byte sizes, expected and actual SHA-256
- Venv path
- Exact pip install command and exit status
- Installed package inventory
- APSW / SQLite / cryptography versions
- Presence/absence of the documented APIs
- Failure warnings/dependency requirements
- Explicit statement: no source changes, repository tests, Gateway/runtime/operational DB/credential/API/Actions activity, or key generation occurred

Status after this work remains:
- Wheel acquisition/hash gate: PASS (operator-reported; rechecked locally in this work)
- Isolated package install/API check: only PASS if all acceptance checks succeed
- Connection-bound Writer/Consumer identity: NOT PROVEN
- Signed Manifest end-to-end: NOT PROVEN
- Poller mandatory identity closure: NOT PROVEN
- Live Writer–Consumer identity: NOT PROVEN
- Overall N2-E: NOT PROVEN
