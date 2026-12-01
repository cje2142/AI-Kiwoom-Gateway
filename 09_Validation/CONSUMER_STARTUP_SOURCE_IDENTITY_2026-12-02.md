# Consumer Startup Source Identity — read-only validation

Branch: `feat/consumer-source-identity-startup-20261202`

## Purpose

Record the Python modules imported by the Consumer Runner at process startup and fingerprint the files currently present at those import origins. The record is written once to the existing Runner stdout stream, which Ops redirects to the Consumer stdout log.

## Fields

- Python PID, version, executable SHA-256 and executable path relative to repository (external paths are redacted as `EXTERNAL_OR_UNRESOLVED`).
- Repository HEAD, branch and dirty-state indicator.
- Ordered `sys.path` entries, represented as repository-relative paths or `EXTERNAL_OR_UNRESOLVED`.
- Runner and four module import origins, loader type, current disk SHA-256, Git Blob SHA-1 and file length.
- Explicit `memory_byte_identity=NOT_PROVEN`.

No command line, secret, environment-variable value, database path, raw market payload, or FID value is emitted. The identity function performs no HTTP request, Adapter request, DB access, Bridge poll/replay, credential lookup, or process operation.

## Interpretation

This records import origin and bytes read from disk at startup. It does not read Python interpreter in-memory code objects and is not proof that live code-object bytes equal current disk bytes. A later disk modification does not rewrite an already imported Python module.

## Windows validation (operator-run)

Run from an isolated clean worktree at the branch's exact HEAD:

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Worktree = 'D:\chatgpr\AI-Kiwoom-Gateway-SOURCE-IDENTITY-VERIFY-20261202'
$Expected = 'BRANCH_HEAD_SHA_FROM_GITHUB'

if (-not (Test-Path (Join-Path $Worktree '.git'))) { throw 'VERIFY_WORKTREE_NOT_FOUND' }
$Actual = (git -C $Worktree rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $Actual -ne $Expected) { throw "EXACT_HEAD_MISMATCH: $Actual" }

$env:PYTHONPATH = Join-Path $Worktree '04_Core\src'
$env:PYTHONDONTWRITEBYTECODE = '1'

python -m py_compile `
  (Join-Path $Worktree '04_Core\src\ai_kiwoom_gateway\consumer\source_identity.py') `
  (Join-Path $Worktree '09_Validation\tools\run_consumer_api.py')
if ($LASTEXITCODE -ne 0) { throw 'PY_COMPILE_FAILED' }

python -m pytest (Join-Path $Worktree '08_Tests\integration\test_consumer_api.py') -q
if ($LASTEXITCODE -ne 0) { throw 'FOCUSED_TESTS_FAILED' }

git -C $Worktree diff --check
if ($LASTEXITCODE -ne 0) { throw 'DIFF_CHECK_FAILED' }
git -C $Worktree status --short
Write-Host 'SOURCE_IDENTITY_OFFLINE_VALIDATION_COMPLETE'
```

This isolated validation does not start Consumer or connect to Adapter. Any future operational use requires a separately authorized Consumer start/restart. Review canonical-worktree and PID side effects before any operation; do not casually use `restart_consumer.ps1`.

## Expected result

The test suite verifies diagnostic schema and field redaction. A later authorized Consumer startup should print exactly one line beginning `CONSUMER_SOURCE_IDENTITY `. Missing or failed identity output means `NOT_PROVEN`, not startup or service acceptance failure.
