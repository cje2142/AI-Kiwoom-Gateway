# Gateway v0.1 Completion Tracker — 2026-12-06 (Evidence-Reuse Plan)

## Objective lock
Complete Gateway v0.1 by reusing exact-HEAD implementation and owner-run validation already recorded. Do not rebuild or rerun accepted scopes. User performs only unavoidable local Windows checks with PowerShell; ChatGPT performs GitHub review, minimal implementation, traceability and handoff.

## Protected rules
- Never modify main, merge or retarget PRs, mark PRs Ready, or run/enable GitHub Actions.
- Keep all existing PRs Draft / Open / Unmerged.
- No live provider/API/OCX login, polling, Adapter/Consumer/Storage lifecycle activation, credentials, orders, execution, or operational DB/SQLite/WAL/SHM access absent separate explicit authorization.
- Preserve READ_ONLY, manual login, execution disabled, orders unauthorized, Consumer isolation, frozen v0.1 contracts and shared Gateway ownership.
- Existing test PASS is reusable only for the exact tested HEAD and declared scope. No PASS inheritance across changed HEADs; synthetic results never prove live installation or production readiness.
- No duplicate full-suite runs unless a changed dependency, regression or acceptance gap requires them.

## Acceptance criteria
1. A dedicated new Storage DB can be created fail-closed, with actual SQLite-owned HANDLE identity tied to the exclusive CREATE_NEW reservation; existing/legacy DB is never attached or probed.
2. One APSW connection is injected into Store, sequence allocator and central Writer; required transaction, Raw BLOB, cursor-CAS atomicity and failure rollback contracts are preserved.
3. Existing Runtime owns Store/Writer/Allocator composition; Host owns Runner lifecycle; Futures Collector uses the Runtime-injected Writer submit seam; Consumer remains independent.
4. A separate disabled-by-default Storage Ops configuration, preflight/status and Host entrypoint exist; preflight is inert and old Adapter/Consumer lifecycle scripts remain unchanged.
5. Adapter source installation identity + process StreamEpoch and durable checkpoint behavior reject unknown or mismatched origins. Live installation attribution/bootstrap are separately evidenced before operational readiness can be claimed.
6. Only the final changed/composed exact HEAD receives focused Windows acceptance and diff/compile checks; inherited exact-HEAD tests are cited rather than rerun.
7. Record exact SHAs, evidence scope, unproven conditions and the single next task. Mark overall COMPLETE only if all criteria are met; otherwise PARTIAL/BLOCKED.

## Work reduction decision
- Treat PR #206, #207, #209, #210, #211, #215, #222 and #223 exact-head results as reusable evidence for their original scopes.
- Do not rebuild Runner, Durable Cursor, synthetic Host composition, Adapter epoch, Windows path inspector, APSW Store/Allocator adapter, or the HANDLE proof.
- Do not rerun historical 539/549/42-pass suites just for reassurance.
- W1 requires only the bridge from the validated APSW/CREATE_NEW handle proof into the actual new-DB factory, plus one exact-HEAD focused Windows run.
- W2 requires source inspection and only the missing production injection seam; no new Runtime/Host implementation unless a concrete contract gap is found.
- W3 reuses PR #208/#209/#212–#215 path/preflight/spec implementation; add only a truly absent independent Ops entrypoint. Do not wire Storage into existing Adapter/Consumer start/stop scripts.
- W4 reuses PR #210/#211 code/tests. Only installed Adapter/OCX attribution and the matching persistent cursor bootstrap remain operational evidence tasks; do not rerun synthetic epoch tests.
- W5 reuses all exact-HEAD component evidence and runs only a minimal set on one integrated exact HEAD that proves changed seams.

## W1 — Exclusive new-DB APSW Factory
Reusable: PR #214/#215 path policy and inspector; PR #217 failure-boundary evidence; PR #220 APSW provenance/evidence contract; PR #221 Adapter; PR #222 Store/Allocator integration; PR #223 Windows same-HANDLE proof (1 pass on exact HEAD ed6e28a0825727dde3cf94520c1a722be96f8f2c).
Accepted on PR #225 exact HEAD `5c43effac71165f64d1797b7a5bcd557ab062a6b`: owner Windows focused run 12 passed / 0 failed across the four declared test files (Windows 11, Python 3.12.10, APSW 3.54.1.0). The pasted output confirms pytest only; compileall, diff-check and final clean-status are not evidenced. Factory W1 implementation and focused Windows tests are accepted. No existing DB Gate A.
Do not rerun PR #223 standalone proof unless PR #225 failure points to that bridge; do not repeat old factory/Store suites wholesale.

## W2 — Runtime / Host composition
Reusable: PR #206 exact-head Windows 539 passed; PR #207 exact-head Windows 549 passed; PR #209 exact-head C2–C5 42 passed; PR #211 integration 5 + focused regressions 14 passed; PR #215 Host wrapper 3 passed.
Remaining: inspect current source and verify only the seams changed by W1: composition root injects one Store factory/connection owner into Runtime; Runtime injects Writer submit callback to Futures Collector; Host owns Runner binding lifecycle; no Consumer changes. Fix only a demonstrable seam mismatch and test only the changed seam.
Do not recreate Runner/Runtime/Host or repeat 539/549/42 suites absent regression evidence.

## W3 — Separate Storage Ops entrypoint
Reusable: PR #208 entrypoint/config contract; PR #209 disabled-by-default pure preflight/status owner validation 42 passed; PR #212 ownership/path contract; PR #213 composition/preflight specification; PR #214 path policy; PR #215 inspector.
Remaining: source inventory whether independent Storage Host Ops entrypoint is already implemented. If absent, add only a disabled-by-default config consumer + inert preflight/status + separate explicit Host start/stop script. Preserve existing Gateway Adapter/Consumer start/stop scripts.
Do not recreate path policy, repeat C2–C5 validation, or auto-start/enable Storage.

## W4 — Installed Adapter identity and cursor bootstrap
Reusable: PR #210 exact-head .NET build (0 warnings/errors), synthetic self-test, 14 Python tests; PR #211 exact amended HEAD 5 integration + 14 regressions. These prove source code/synthetic epoch behavior only.
Remaining: one read-only operator inventory that ties actual installed/loaded Adapter binary to installation identity and verifies the source identity/epoch carried by events. Separately identify the exact new Storage DB/source key and the last persisted Adapter sequence for that same identity; bootstrap only from authoritative matching evidence. Gate C and Gate B stay BLOCKED until both are proven.
Do not derive identity from OCX filename/hash alone; use REST cursor, diagnostic DB or isolated adapter_sequence=135184; login/poll/subscribe as part of inventory.

## W5 — Minimal final exact-HEAD verification and closeout
Reusable: all accepted component results above, each retained with its exact SHA/scope.
Remaining: assemble only required commits on one isolated integration line (preserve all component PRs); source/diff review; run one focused Windows set for W1 factory + changed W2/W3/W4 seams, plus only dependencies required by those tests; verify clean tree and exact HEAD; record final evidence and status.
Do not rerun full history suites or claim live operation from synthetic tests.

## Explicit exclusions
- Existing/legacy DB attachment/migration Gate A (PR #216/#224); not required for a fresh dedicated DB.
- REST endpoint/field changes, 0B/0D normalizer/DQ/schema changes, strategy/signals/dashboard, scheduler/watchdog expansion, Consumer redesign, VFS redesign, consumer DB unification.
- Live production activation, credentials, orders, execution or automatic startup.

## Existing exact-HEAD evidence registry
- PR #206 6535ed468e8b70459e7128ccc5ca98a09004e6d6: owner Windows 539 passed; synthetic Runner scope.
- PR #207 b80ea24c6340d07adff87ffcdf4cb891163f62d0: owner Windows 549 passed; durable cursor/runtime synthetic integration scope.
- PR #209 b25a0663199c12dbef8129a0a2437375ea4a9f1a: owner Windows 42 passed; synthetic C2–C5/preflight scope.
- PR #210 b1d584bbc334b6392bf39442786e43ebfbdef434: .NET build 0 warnings/errors, synthetic self-test, 14 focused tests; OCX not instantiated.
- PR #211 d404010cbea2a0d597bd2fdd5c0307ac4d0b3d28: integration 5 + focused regressions 14 passed; epoch behavior synthetic only.
- PR #215 48bf850faf06dfd2125802e1bfb670b6993c2114: 13 passed, 2 skipped; Host wrapper 3 passed and historical Host/Runtime regressions 27 passed; factory code at that HEAD was stdlib and is superseded by W1 attempt.
- PR #217 6e700ae3f12ca16b996dadb8a7596206224648c5: Windows 5 passed on failure-boundary scope.
- PR #219 f9813a2b2b930577d2c5321a17aea014cd477239: 17 passed on test-only facade scope; not a production adapter.
- PR #222 9bf0d4d904b55f887d6352c2dd9c747d822a9683: targeted 16 passed; broader Storage 48 passed, 1 skipped; synthetic Store/Allocator injection.
- PR #223 ed6e28a0825727dde3cf94520c1a722be96f8f2c: Windows same-connection SQLite HANDLE identity test 1 passed on disposable new DB.
- PR #225 `5c43effac71165f64d1797b7a5bcd557ab062a6b`: owner Windows focused validation 12 passed / 0 failed; compileall/diff-check/final clean status not shown; Draft/Open/Unmerged.

## Current status
- Frozen v0.1 rules/contracts: PRESERVED.
- W1: ACCEPTED — PR #225 exact HEAD `5c43effac71165f64d1797b7a5bcd557ab062a6b`, four focused Windows test files 12 passed / 0 failed. Compileall/diff-check/final clean status remain unreported.
- W2: COMPONENTS VALIDATED; production seam inspection/connection PENDING.
- W3: contract/preflight components validated; independent entrypoint inventory PENDING.
- W4: synthetic code validated; installed identity + operational cursor bootstrap BLOCKED/NOT PROVEN.
- W5: NOT STARTED; depends on W1–W3 minimal seams and W4 evidence.
- Overall Gateway v0.1: PARTIAL — no production Storage activation or readiness claim.

## Next single task
W2: source-only review of the current Runtime/Host/Writer composition seams. Reuse the exact-HEAD results listed above; only fix a demonstrable missing or incompatible injection seam and test only that seam. No duplicate historical full-suite runs.