# R04 Stop Guard — isolated behavioral test design (2026-12-22)

## Pinned scope
- Review base: `991896c214b8d1f552fb532b321563656f041006`
- Stop candidate: `fix/g1-scm-sequence-stop-guard-20261222` at `6009fe905140154bd119f60ad508dbfd2979fd3e`
- Stop script blob: `0d60e8d29a90f18aaff7bd07db808e6794dcee75`
- Existing static test blob: `612ca443b788282f67bdc92d0b2bbe3c240e0259`
- Reused R8: Issue #229 comment #7937862117, exact HEAD `ee7935d6a604364833c3fe6452fbba98d1098903`, 9 tests PASS.
- R8 test blob: `b4bfb8d8219f34c866057b43d19c7db019aea7b3`.

## Behavioral scope and harness boundary
The R8 test is bound to an older source version that delegates to a strict shared contract module. The Stop candidate under test has inline account, ImagePath substring, activation path, reparse and SHA checks. R8 evidence is reusable context, not test evidence for the candidate's inline implementation.

Run the candidate script only in a separate child PowerShell interpreter. Build a temporary repo/config/activation fixture under pytest `tmp_path`; do not touch ProgramData, runtime, repository working files, SCM, processes, network, Adapter/Consumer, or DB/SQLite.

Before invocation, shadow every host-facing command used by the current script:
- `Get-Service`, `Get-CimInstance`, `Stop-Service`, `Test-Path`, `Get-Item`, `Get-FileHash`, `Get-Content`.
- Any future host-facing command introduced by a patch must be added to the mock allowlist and reviewed before execution.
- Mock `Stop-Service` must record named service, object identity, and exact call count. It must never delegate to the native cmdlet.
- `Get-Service` / `Get-CimInstance` return synthetic objects only.
- Test-file commands may read/write only the synthetic `tmp_path`.
- Reparse-point behavior should use a mocked item with the ReparsePoint flag, not a real symlink.
- On every success/failure, emit JSON plus a call trace; assert no native SCM commands can resolve.
- Prohibit `sc.exe`, `Get-Process`, `Stop-Process`, `taskkill`, `TerminateProcess`, PID enumeration, network, DB/WAL/SHM/Raw/Cursor/SQLite and any activation write outside temp fixtures.

## Reuse: do not duplicate R8 evidence
Do not repeat R8 cases for wrong ImagePath, DescribeOnly, Stop-Service failure, generic Start/Status behavior, or PowerShell parser syntax-only checks. Existing candidate static source assertions are not behavioral evidence and do not replace these tests.

## Candidate-specific cases
| ID | Input variation | Required result |
|---|---|---|
| R04-B01 | wrong service account | refuse; Stop-Service calls = 0 |
| R04-B02 | missing --activation-file | refuse; calls = 0 |
| R04-B03 | missing or malformed --activation-sha256 | refuse; calls = 0 |
| R04-B04 | duplicate/ambiguous activation switches | refuse; calls = 0 |
| R04-B05 | switch order or quoting malformed | refuse; calls = 0 |
| R04-B06 | entrypoint token missing/wrong/substring bait | refuse; calls = 0 |
| R04-B07 | activation file missing | refuse; calls = 0 |
| R04-B08 | activation item ReparsePoint | refuse; calls = 0 |
| R04-B09 | activation hash mismatch | refuse; calls = 0 |
| R04-B10 | valid pin, Running service | Stop-Service exactly once on exact named service object |
| R04-B11 | valid pin, already Stopped | Stop-Service calls = 0; return ALREADY_STOPPED |

The current regex-based candidate does not parse a unique, exact executable/argv token sequence. B02–B06 must be written as desired strict behavior. A failing result on the current source is a real source-contract finding, not a reason to weaken the test.

## Proposed test artifact
- `_review_proposals/R04/test_stop_storage_ingestion_host_r04_behavior_proposal.py`
- Keep the candidate source as an exact pinned text fixture if the harness runs against a copied candidate script. Record both fixture file SHA-256 and Git blob SHA. Do not load code from a moving branch at test runtime.
- The test itself must not call Git/GitHub or discover refs.
- Test matrix remains proposal-only until the real PowerShell harness is reviewed.

## Execution gate
1. Review source and harness allowlist.
2. Run `python -m py_compile` on only the proposed file.
3. Run only the focused file on owner Windows using a unique `--basetemp`.
4. Record exact candidate HEAD/blob, test branch HEAD, Python/pytest versions, complete stdout/stderr and exit code.
5. Preserve temp, logs and untracked artifacts.

## Status
Design only. No behavioral test run is claimed. R04 remains PARTIAL; Mock PASS is not live SCM or production-readiness proof.
