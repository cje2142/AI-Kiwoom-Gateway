# N2-E Offline Wheelhouse — Python Discovery Addendum
Date: 2026-11-25
Applies to: PR #124 procurement procedure

## Latest attempt
Codex could not find the Windows `py` launcher. No Python version, architecture, ABI, pip, wheel, hash, or wheelhouse could be confirmed. No download, install, source change, or test was performed. This is a correct fail-closed outcome.

## Revised local discovery (read-only)
Do not assume `py` exists. In the target user session, run:

```powershell
$ErrorActionPreference = 'Stop'

Write-Host '=== COMMAND DISCOVERY ==='
Get-Command python.exe, python3.exe, py.exe -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType

Write-Host '=== PATH LOOKUP ==='
where.exe python 2>$null
where.exe python3 2>$null
where.exe py 2>$null

Write-Host '=== COMMON INSTALL LOCATIONS ==='
$Candidates = @(
    "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python313-32\python.exe",
    "$env:ProgramFiles\Python313\python.exe",
    "${env:ProgramFiles(x86)}\Python313-32\python.exe",
    'C:\Python313\python.exe',
    'C:\Python313-32\python.exe'
)
$Candidates | ForEach-Object {
    [pscustomobject]@{ Path = $_; Exists = (Test-Path -LiteralPath $_ -PathType Leaf) }
} | Format-Table -AutoSize
```

If an exact executable path exists, run only that executable for identity:

```powershell
$Python = 'FULL_PATH_TO_CONFIRMED_PYTHON.EXE'
& $Python -c "import sys,platform,struct,sysconfig; print('executable=',sys.executable); print('version=',sys.version); print('implementation=',sys.implementation.name); print('machine=',platform.machine()); print('bits=',struct.calcsize('P')*8); print('platform=',sysconfig.get_platform()); print('cache_tag=',sys.implementation.cache_tag)"
& $Python -m pip --version
```

The second command may report that pip is unavailable; do not bootstrap pip, run ensurepip, install Python, or modify PATH. Report the result and stop if pip is missing or if the interpreter is not the intended CPython 3.13.15 runtime.

## Hard stop
If no interpreter executable is identified, do not download wheels. Ask the operator to provide the intended Python executable path or install/repair Python through their approved IT/software process. Do not fetch an arbitrary current Python installer.

## Wheel selection gate
Only after interpreter identity is confirmed may the exact CPython ABI and Windows platform wheel tags be selected from official PyPI file metadata. Preserve exact official artifact filename, size, URL and SHA-256. No guessed `win_amd64` / `win32` selection.

## No change to N2-E status
Package availability remains NOT PROVEN. Connection-bound SQLite identity, manifest signature, mandatory Poller identity, live Writer–Consumer identity and overall N2-E remain NOT PROVEN. This document does not authorize downloads, installs, key generation, source changes, runtime access, or tests.
