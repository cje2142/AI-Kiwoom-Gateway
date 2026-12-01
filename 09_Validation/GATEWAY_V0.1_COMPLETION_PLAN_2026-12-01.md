# Personal Integrated Gateway v0.1 — One-Day Completion Plan

Date: 2026-12-01
Status: PLAN / NOT EXECUTED
Repository: cje2142/AI-Kiwoom-Gateway
Baseline Main: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`

## 1. Decision

Deliver a usable personal, local-only, read-only Kiwoom Gateway using existing Main implementation and previously accepted operational evidence. Do not continue broad platform development as a prerequisite for first use.

This is a minimum usable release, not a claim that every historical roadmap, N2-E security enhancement, long-duration shadow study, remote operation, or institutional deployment requirement is complete.

Two-person operating model:
- Assistant: inspect current Main, design the smallest necessary change, prepare a focused branch/PR, review code and existing evidence.
- User: run the supplied PowerShell commands on the Windows machine, perform manual Kiwoom login, observe live read-only behavior, and return exact output.
- Reuse accepted evidence. Do not repeat a passed test unless the tested source/contract changed or it is a direct release blocker.

## 2. v0.1 Scope Lock

### Required

1. One Windows x86 Kiwoom OpenAPI+ Adapter process, using the existing manual interactive login.
2. One localhost-only Consumer process.
3. Existing futures realtime path retained without redesign.
4. Opt-in stock realtime for the agreed symbols 005930 and 000660, using the existing stock event queue and Bridge.
5. Existing read-only Consumer REST/WebSocket/Bundle/Snapshot/Quality contracts reused.
6. REST on-demand read-only capability remains optional; no credentials are required to start the Adapter/Consumer realtime path.
7. Existing Start / Status / Stop / Monitor operations reused.
8. Explicitly visible health and data-quality state; do not label PARTIAL/DEGRADED data as complete.
9. `execution_enabled=false`, `orders_authorized=false`, localhost-only binding, manual login, no auto-start and no automatic recovery.

### Explicitly deferred after v0.1

- Full N2-E release trust, AWS KMS, signed Receipt v2, full installed-artifact inventory and Windows handle/ACL proof.
- Automatic login, reconnect/restart, automatic recovery or PC boot startup.
- Remote/public transport, cloud relay, external monitoring.
- Long-term raw archive, automated retention deletion, full crash-recovery archive workflows.
- New strategies, signal logic, feature expansion or downstream Master behavior.
- Broad test framework expansion, duplicate evidence documents, GitHub Actions.
- Order/account execution, SendOrder/SendOrderFO, account reads and any order authorization.

Deferral does not remove existing files or disable unrelated existing capabilities. It means these items are not release blockers for this personal local v0.1.

## 3. Baseline Evidence to Reuse

Use current Main source as accepted implementation. Reuse these records only within their stated scope:

- Adapter Batch 1-3 build/structural self-test and futures Production OCX evidence (68 events; prior Normalizer/DQ replay VERIFIED 68 / ACCEPT 68).
- Existing 2026-09-28 stock 0B/0D WebSocket Production evidence (23 trade + 10 orderbook; VERIFIED 33 / ACCEPT 33) for field semantics and normalizer behavior only. It does not certify the newer OCX-to-local-HTTP stock ingress.
- Consumer API Batch 1-2 read-only API, WebSocket, Bundle, Readiness and regression evidence.
- Ops Hardening Batch B/C: manual start/stop safety, duplicate-start behavior, status/monitoring and offline replay/security audit evidence, within their dated validation scope.
- Existing Windows user-run PR #163 exact-head checks: Python compile and Consumer integration test (5 passed); read-only Bridge observation of live stock events/snapshots. PR #163 remains a candidate and is not accepted Main code.
- Existing M1 tests and Adapter FIFO boundary tests. Do not duplicate or rerun them absent a code change or release-blocking failure.

Historical proof must not be stretched across a different transport, source identity, runtime instance, or later code revision.

## 4. Minimal Implementation Changes

First inspect Main and the actual existing launcher/config contract. Make only the following changes if they are demonstrably necessary:

1. Reconcile `10_Ops/config/ops_config_v0.1.json` with the existing manual-login contract:
   - `auto_start=false`
   - `openapi_login=MANUAL_INTERACTIVE`
   - `execution_enabled=false`
   - `orders_authorized=false)
   - Adapter/Consumer bind only to `127.0.0.1`
   - select `005930` and `000660` in `adapter.stock_symbols` for the first personal run.
   - Do not set `consumer.market_capture.enabled=true` unless an already verified existing DB/cursor/age tuple is available and explicitly needed. The realtime Adapter-to-Consumer path must not depend on Market Capture DB.
2. Verify whether `adapter.request_login_on_start` is consumed by the existing launcher. Resolve any contradiction with manual-login policy by changing the smallest single config/script behavior; never automate credential entry or login acceptance.
3. Verify the configured Adapter executable and Consumer Python runner exist at their configured paths. Build the x86 self-contained Adapter into the existing expected output path only if the required executable is absent or stale.
4. Do not change frozen Normalizer/DQ/Snapshot semantics, source lineage, continuity latches, replay policy, DB behavior or trust policy to make a green status.

No change is authorized solely for documentation polish or to make old Draft PRs mergeable.

## 5. One-Day Work Order

### Block A — Main baseline and configuration (Assistant, then User)

- Confirm current Main SHA and clean isolated validation worktree.
- Inspect the actual launcher, config, executable path and Consumer runner.
- Prepare a minimal config/launcher patch only if Block A identifies a real startup blocker.
- Keep the patch limited to required startup behavior and v0.1 symbols.

Exit: one exact candidate SHA; no Main direct edit; no unrelated file changes.

### Block B — Offline package/startup preflight (User)

From the isolated candidate worktree:

- Run existing SafeOffline validation once.
- If Adapter executable is absent/stale, publish self-contained win-x86 and run `--self-test`.
- Confirm only the pre-existing documented warnings remain; report exact skipped checks.
- Do not run GitHub Actions.

Exit: exact HEAD, SafeOffline summary, Adapter publish/self-test result. Do not repeat tests already passed at the same exact HEAD.

### Block C — One controlled live run (User)

Only during an appropriate Kiwoom market session, with the user's manual approval:

- Start using existing Ops Start command.
- Complete the normal manual Kiwoom Production login in the UI.
- Confirm Adapter RUNNING / Connected / PRODUCTION / realtime registered / execution disabled.
- Confirm Consumer RUNNING / health reachable / read_only=true / execution_enabled=false.
- Verify the opt-in 005930 and 000660 stock events reach Consumer; verify the existing futures path remains available.
- Read the existing stock/futures Snapshot and Quality endpoints once per required symbol/type. Capture status, timestamps, quality and continuity fields; do not repeatedly poll or capture.
- Do not run REST capture if credentials are unavailable; REST is optional for this release.
- Do not change DB, Writer, process lifecycle beyond this controlled start, subscriptions beyond the two agreed symbols, or Adapter login state beyond manual user action.

Exit: single bounded evidence packet proving Adapter->Consumer delivery for stock and futures, including any PARTIAL/DEGRADED/RESET_REQUIRED condition. An observed data event is not automatically a VERIFIED data-quality result.

### Block D — Stop and release decision (User + Assistant)

- Use existing Status, then Stop for the managed pair after evidence capture.
- Confirm both managed processes STOPPED and safety flags unchanged.
- Assistant reviews exact evidence against the v0.1 acceptance checklist.
- Record PASS / CONDITIONAL PASS / BLOCKED. Do not turn unknown states into PASS.

Exit: one release decision and a concise handoff.

## 6. Release Acceptance

All are required for the claim "Personal Gateway v0.1 usable":

1. Adapter starts once and serves localhost port 18765.
2. User can manually log in to Kiwoom Production; status shows Connected and correct Production server.
3. Execution and order authorization remain false.
4. Consumer starts once and serves localhost port 18766; health is read-only.
5. Stock events for 005930 and 000660 are observed through OCX -> Adapter local HTTP -> Consumer.
6. Existing futures realtime path remains operational through Consumer.
7. Stock/futures Snapshot and Quality APIs respond, with true quality/continuity states exposed.
8. Existing Ops Status correctly identifies READY, WAITING, DEGRADED and STOPPED cases without masking component failure.
9. Managed Stop ends Adapter and Consumer cleanly.
10. No new credential, order, account, remote listener, auto-login or automatic recovery path is introduced.

If live stock flow cannot be verified in the one-day window, do not claim full v0.1 acceptance. Deliver the verified futures/Consumer baseline as a conditional local runtime and record stock live-ingress as the one remaining blocker; continue operating only where current quality gates allow.

## 7. Explicit Non-Goals / Guardrails

- No direct Main edits, PR merges, branch retargeting, GitHub Actions or broad cleanup.
- Preserve all existing branches, worktrees, logs, artifacts and evidence.
- No process restarts, Adapter shutdown, Consumer shutdown, login, database access or HTTP requests except during the separately approved Block C live run.
- Before Block C, do not make any runtime or process lifecycle change.
- No reading/emitting credential values; no REST credentials required for realtime startup.
- No raw FID payload in reports; redact secrets, account identifiers and unnecessary machine/process details.
- No automatic promotion from PENDING_DIRECT_RUNTIME to DIRECT_RUNTIME.
- Do not clear RESET_REQUIRED or change DQ/continuity policy to force release PASS.
- N2-E and other deferred PRs remain preserved for post-v0.1 operational hardening review.

## 8. Current Known Blockers / Assumptions

- Main config currently has `adapter.stock_symbols=[]`; the first personal live run needs explicit opt-in for 005930 and 000660.
- Main config sets manual login policy but also has `adapter.request_login_on_start=true`; inspect actual launch semantics before deciding whether this is a policy contradiction or simply a request to show the login UI.
- Main config has `auto_start=false`; retain.
- Consumer market capture is disabled and its DB path is empty; keep it disabled for first launch.
- Main stock Bridge still reports `source_verification=PENDING_DIRECT_RUNTIME` and latches `RESET_REQUIRED` after overflow/gap. Do not override this policy. The new stock path may remain PARTIAL/DEGRADED until a separately reviewed versioned lineage and continuity contract exists.
- Process command line/path does not by itself prove Python modules already loaded into memory.
- Historical adapter README says stock realtime was unvalidated; later operator evidence observed live stock events on a PR worktree. Main's accepted status must be reviewed on the actual candidate source, not inferred from PR-only code.
- Existing production account/session availability is user-controlled and must be handled through the normal manual UI only.

## 9. Post-v0.1 Work Queue

Only after personal v0.1 starts and provides useful data:

1. Decide whether the observed stock PARTIAL/DEGRADED limitation materially blocks intended use. If yes, design a small versioned OCX/HTTP source-lineage and explicit continuity reset contract.
2. Complete only the N2-E artifact/Writer identity controls that materially protect the actual deployment and storage model.
3. Add long-duration/reboot/reconnect evidence only as real operational need appears.
4. Consider remote monitoring, retention Apply, cloud/KMS and additional markets only on explicit need.

No task in this queue blocks the minimum local read-only v0.1 unless it becomes a demonstrated safety or correctness blocker.

## 10. Done Definition

Gateway v0.1 is done when the nine release functions above are usable on the user's Windows PC in a single normal manual session and the managed pair can be cleanly stopped. The project then moves from "build more infrastructure" to "operate the personal Gateway and add only observed, necessary improvements."

Plan status remains NOT EXECUTED until Windows operator evidence is supplied.
