# Gateway v0.1 Completion Tracker — 2026-12-06

## Objective lock
Complete the Gateway v0.1 implementation path using existing validated work. Preserve the frozen v0.1 architecture/data contracts and the two-person operating model. User performs local Windows actions from PowerShell; ChatGPT handles GitHub source review, scoped implementation, tests that can be run here, and evidence recording.

## Protected rules
- Do not modify `main`, merge or retarget existing PRs, mark PRs ready, or run/enable GitHub Actions.
- Keep all existing PRs Draft / Open / Unmerged.
- No live provider/API/OCX login or polling, Adapter/Consumer/Storage lifecycle activation, credentials, orders, execution, or production database/SQLite/WAL/SHM access without a separate explicit authorization.
- Preserve READ_ONLY, manual login, execution disabled, orders unauthorized, Consumer isolation and existing frozen contracts.
- Reuse existing owner-run Windows results only for the exact HEAD and test scope documented. Never transfer PASS across commits or infer operational readiness from synthetic tests.

## Fixed acceptance criteria
1. A dedicated *new* Storage DB path can be resolved and exclusively created fail-closed; no existing/legacy database is attached or probed.
2. A single approved APSW connection/handle is injected consistently through Store, sequence allocator and central Writer; transaction, error, Raw BLOB and cursor CAS atomicity are preserved.
3. Runtime owns the Store/Writer composition; Host owns Runner lifecycle; OpenAPI Futures collector submits only through the injected central Writer seam; Consumer remains independent.
4. A separate Storage Host Ops entrypoint/config provides pure preflight/status and remains disabled by default. Existing Adapter/Consumer start/stop ownership is not silently changed.
5. Adapter source installation identity + per-process StreamEpoch are validated against emitted events; checkpoint bootstrap/continuation is explicit and rejects mismatches or unknown origins. Synthetic identity tests do not count as installed OCX attribution.
6. Exact composed HEAD passes focused Windows tests and source/diff checks. Local provider/OCX identity and a bounded authorized read-only observation are recorded separately before calling the path operational.
7. Update this tracker with exact HEADs, owner/local test evidence, remaining block reasons and next single task.

## Fixed remaining work — ordered
### W1 — Finish exclusive new-DB APSW Storage factory (next implementation)
- Reuse PR #214/#215 path policy/Windows inspector, PR #217 failure boundaries, PR #220 packaging contract, PR #221 adapter, PR #222 Store/Allocator integration and PR #223 same-HANDLE proof.
- Implement the production factory only for a new dedicated DB. It must consume the exclusive reservation safely, bind the SQLite-owned HANDLE identity to the same live connection used by Store/Allocator/Writer, and fail closed on every unsupported/mismatched condition.
- Keep the existing DB Gate A path out of scope. Do not downgrade to pathname reopen or unsafe stdlib fallback.

### W2 — Complete Storage Runtime/Host production composition
- Reuse PR #206/#207 Runner + durable cursor and PR #209 synthetic composition.
- Resolve the existing injection seam discrepancy explicitly: Collector's submit callback must be the Runtime-provided Writer submit interface; no private monkey-patching.
- Runtime is single owner of DB/Store/Allocator/Writer; Host is lifecycle owner; Consumer stays separate.

### W3 — Add independent Storage Host Ops preflight/entrypoint
- Disabled-by-default config with explicit DB path, schema v0.2, source identity and collector identity.
- Pure preflight/status must not create/open DB or instantiate provider; a separate opt-in Host start/stop must remain separate from existing Adapter/Consumer lifecycle scripts.
- No automatic enablement or startup.

### W4 — Adapter source identity and checkpoint bootstrap gate
- Keep PR #210/#211 synthetic identity and epoch separation.
- Produce owner-side read-only inventory/attribution of the installed Adapter/OCX identity only when explicitly authorized; no login or subscription is implied.
- Record exact source identity, process epoch, event sequence origin and last durable cursor; bootstrap only with explicit evidence. Fail closed if any item is unknown/mismatched.

### W5 — One final exact-HEAD acceptance run and closeout
- Combine only the necessary W1–W4 commits into one isolated integration worktree/branch; preserve each existing PR unchanged.
- Run focused tests + relevant regressions on Windows exact HEAD, clean diff/status, and record exact evidence.
- Gateway v0.1 can be called COMPLETE only when all acceptance criteria are met. Otherwise report PARTIAL/BLOCKED with the precise single blocker.

## Explicitly excluded from this completion track
- Existing/legacy DB attachment and migration Gate A (PR #216/#224); separate project concern, not needed for a fresh dedicated DB.
- REST endpoints/fields, 0B/0D normalizer/DQ/schema contracts, strategy/signals, dashboard, scheduler/watchdog expansion, Consumer redesign, VFS redesign, consumer DB unification.
- Any live production operation, credentials, orders or execution.

## Existing evidence (do not rerun without a specific failure)
- PR #206 owner Windows exact HEAD: 539 passed (synthetic polling runner scope).
- PR #207 owner Windows exact HEAD: 549 passed (durable cursor/runtime scope).
- PR #209 owner Windows exact HEAD: 42 passed (synthetic composition/preflight scope).
- PR #210 owner Windows build + synthetic tests: .NET build 0 warnings/errors; 14 focused Python tests passed; OCX not instantiated.
- PR #211 owner Windows exact HEAD: 5 integration tests passed; epoch behavior synthetic only.
- PR #215 Windows exact HEAD: 13 passed, 2 skipped; separate existing Host/Runtime regression 27 passed; no production Factory.
- PR #217 owner Windows: 5 passed on its prototype/failure-boundary scope.
- PR #218: test-only harness; owner validation status must be checked before relying on it.
- PR #219: historical 17 passed at exact HEAD f9813a2; applies to test-only facade, not production adapter.
- PR #222 owner Windows exact HEAD 9bf0d4d: targeted 16 passed; broader storage 48 passed, 1 skipped; synthetic Store/Allocator adapter injection only.
- PR #223 owner Windows exact HEAD ed6e28a: 1 passed; same SQLite-owned HANDLE and CREATE_NEW reservation for a disposable new DB only.
- PR #224: existing DB Gate A inventory; explicitly excluded here.

## Current fixed status
- Frozen v0.1 architecture/data contracts: PRESERVED.
- New Storage implementation: PARTIAL — synthetic components/proofs exist; production factory and full Runtime/Host wiring are not established.
- Installed Adapter/OCX attribution and real cursor bootstrap: NOT PROVEN.
- Operational Storage activation: NOT AUTHORIZED / NOT RUN.
- Overall Gateway v0.1 completion: PARTIAL, not yet complete.

## Next task
W1 only: inspect the exact current PR #215 + #222 + #223 source and produce the smallest production new-DB APSW factory implementation on an isolated branch. Do not begin W2 until W1 source and exact-HEAD Windows evidence are accepted.
