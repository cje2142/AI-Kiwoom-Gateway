# Bootstrap Python invocation — minimal isolated candidate

## Base and scope
- Base RC: `feat/g1-personal-minimum-20261223` @ `7fbefe85735c4f75e33a34b2d503a8168f79571c`
- Candidate branch: `fix/bootstrap-python-script-file-20261228`
- Only production source file in scope: `10_Ops/scripts/bootstrap_storage_source_cursor.ps1`
- Root cause evidence: PowerShell 5.1 direct multiline native `python -c $pythonWrite` failed; byte-identical source passed as a .py script and via Python subprocess; TEMP SQLite INSERT/readback/idempotency passed.

## Minimal design
Replace only the direct multiline `-c` invocation with:
1. Generate a GUID-named `.py` path under `$env:TEMP`.
2. Write the exact embedded `$pythonWrite` text as UTF-8 without BOM.
3. Keep DB path, SourceIdentity, CollectorId and initial cursor as independent process arguments.
4. Capture `$LASTEXITCODE` immediately after Python returns.
5. Throw on nonzero exit.
6. In `finally`, delete only the generated exact temp file.
7. If cleanup also fails, surface both the original execution failure and cleanup failure; if execution succeeded but cleanup failed, fail closed and report the leftover path.

No DB path or mutable state is embedded in the temporary source file.

## Invariants
- No change to Preflight/read-only path.
- Python writer remains reachable only after existing Apply and ShouldProcess gates.
- No change to SQL, transaction boundaries, cursor key, initial sequence 0, Raw preservation, post-write verification, 4096 retained-event guard, SourceIdentity checks, or CollectorId.
- No Adapter, Consumer, Storage Host, SCM, Market Capture, order or Execution action.
- No production Apply test.

## Required isolated failure-path tests
1. Success: exact code written without BOM; temp SQLite insert/readback and identical second run.
2. Python nonzero: use a controlled fake executable or test harness; assert nonzero is surfaced and temp script is removed.
3. Write failure: force a TEMP-only unwritable/invalid target in a test harness; assert no Python process is launched and no unrelated file is deleted.
4. Cleanup failure: inject/remove failure in a test harness; assert fail-closed error preserves original Python failure and identifies exact temp path.
5. PowerShell 5.1 parser check.
6. Focused offline tests for Bootstrap invariants and regression that only Apply invokes writer.
7. Diff audit: exactly one source file changed; no 4096 guard/Preflight/SQL/identity changes.

## Status
Design and source candidate only. No production use, Bootstrap Apply, Manager Apply, Adapter transition, service start, GitHub Actions, or merge.