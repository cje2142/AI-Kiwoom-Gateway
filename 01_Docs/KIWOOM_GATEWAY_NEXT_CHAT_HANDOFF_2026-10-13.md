# AI-Kiwoom-Gateway — Next Chat Handoff (2026-10-13)

## Project identity
- GitHub repository: `cje2142/AI-Kiwoom-Gateway`
- Work branch: `test/stock-ingestion-runtime-20261013`
- **Only authorized local project root:** `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Last confirmed local HEAD supplied by operator: `8bd3c54c3032de345c4fe0eb68da3838d0eab5ed`
- New remote documentation commit created for this handoff: see the branch's latest commit; local HEAD must be fast-forward synced before next local change.
- Main handoff: `01_Docs/KIWOOM_GATEWAY_STOCK_INGESTION_HANDOFF_2026-10-13.md`
- Continuity proposal: `01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md`

## Mandatory local path access rule
All future AI-Kiwoom-Gateway work must inspect/read/write/build/test/back up files only under `D:\\chatgpr\\AI-Kiwoom-Gateway` and its descendants.
- Do not access another local path, old clone, temporary checkout, sibling project, or external build directory without the operator's explicit prior permission for that path.
- No file search, comparison, copy, move, write, cleanup, or migration against other paths without permission.
- If a task cannot be done inside the authorized root, stop and ask for authorization for the specific required path. Do not silently pick a workaround.
- The operator intends to consolidate prior project traces under the authorized root. Do not automatically move/copy/delete anything. First produce a proposed inventory/migration manifest; external source roots still require explicit approval.
- Prior examples using `%TEMP%` for isolated builds are superseded by this boundary. If an isolated output directory is required, use a carefully chosen untracked/in-repo directory under the approved root and ensure the existing running executable is not overwritten.
- This local path rule does not authorize live runtime operations, network capture, deployment, process control, or GitHub main/PR mutation.

## Latest operator-run validation
The operator supplied the following PowerShell output at local HEAD `8bd3c54c3032de345c4fe0eb68da3838d0eab5ed`:
- Focused 12-file offline continuity regression suite: **49 passed, 0 failed, 1 non-failing StarletteDeprecationWarning in 0.61s**.
- `git diff --check`: clean.
- `git status --short --branch`: clean, tracking `origin/test/stock-ingestion-runtime-20261013`.
- The move from code-tested `92e28febd35a51eed2f948b5b681d1f2bb238b0d` to `8bd3c54` was documentation-only; source behavior did not change.
- Warning: Starlette/httpx TestClient deprecation; non-blocking.
- These tests are offline/synthetic and do not prove live Kiwoom OCX callback correctness or live stock ingestion.

## Key project findings
1. The stock adapter/bridge path is implemented on this feature branch and kept opt-in; no production stock subscription was enabled by this backup.
2. Stock runtime synthetic integration covers 0B/0D normalization through ConsumerRuntime, snapshot mapping, read-only health flags and BLOCK-gate behavior.
3. Stock bridge continuity handling latches `RESET_REQUIRED` on overflow/gap; empty overflow response does not fabricate an event.
4. Poison/unsupported event handling blocks cursor advancement and later events until explicit retry.
5. Quality evaluation can classify continuity warnings as `DEGRADED`; ConsumerRuntime currently blocks snapshot advancement only for `BLOCK`, so degraded observations may still advance snapshots.
6. FeatureEngine can clear its sequential-state latch on a canonical event marked `CONTIGUOUS`, while the stock bridge currently keeps its own `RESET_REQUIRED` latch. This is an unresolved design/policy boundary, not approved to change.
7. Bridge startup currently starts at latest sequence (retained events are skipped) by default; do not change replay policy without an explicit design review.
8. Extra FIDs `9081`, `1030`, `1031`, `1314`, `1315`, `1316` need checking against installed KOA Studio realtime registry. Core FID review is source/manual-level; no live callback evidence exists.

## Current proposal status
`01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md` is design-only and **not approved for implementation**.
- Decision A: recommended explicit, auditable recovery/reseed barrier before clearing a sequence reset.
- Decision B: recommended splitting latest observation visibility from continuity-safe derived state.
- No code, data-quality weights, canonical v0.1 contract, production endpoint settings, or execution policy should change until the policy owner approves.

## Next steps
1. Start from `D:\\chatgpr\\AI-Kiwoom-Gateway`; fast-forward pull only `origin/test/stock-ingestion-runtime-20261013`, then confirm branch, status and HEAD.
2. Review the continuity policy proposal; do not implement until Decision A/B are explicitly approved.
3. Inspect installed KOA Studio FID/type registry for the six FIDs above without logging in or registering a realtime subscription. Capture exact displayed real-type and field labels; otherwise keep each FID unverified.
4. If implementation changes are later approved, test locally/offline with session-only `PYTHONPATH="$PWD\\04_Core\\src"`, record exact test output, `git diff --check`, status and HEAD in the main handoff.
5. Plan old trace consolidation only within the authorized-path boundary and only after explicit approval for each external source root. Do not delete or move anything speculatively.

## Safety invariants
- Do not run GitHub Actions; usage is exhausted.
- Do not change, merge or force-push `main`; do not change PR state.
- Do not stop/restart/modify running Adapter or Consumer processes.
- No Kiwoom login, live subscription/capture, production validation or order execution.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- Do not claim the GitHub connector ran pytest or Windows build tests; those outputs come from the operator.
