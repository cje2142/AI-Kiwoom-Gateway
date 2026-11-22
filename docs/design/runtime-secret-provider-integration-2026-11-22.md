# Runtime Secret Provider Integration — Bounded Design

Date: 2026-11-22
Status: DESIGN ONLY — no runtime implementation authorized by this document.

## Parent and baseline
- Parent branch: `test/offline-provider-consumer-contract-20261122`
- Parent HEAD expected at branch creation: `00fb9b5418d4345cf1a90c55e4c711849a3e4b90`
- PR #94 and PR #103 remain Open / Draft / not merged.
- Main is not a target and must not be changed.

## Read-only findings
1. `04_Core/src/ai_kiwoom_gateway/auth/kiwoom_issuer.py`
   - `KiwoomTokenIssuer.__init__` accepts `secrets: SecretProvider`.
   - `issue_token()` calls `get_app_key()` and `get_app_secret()`.
   - This is already the intended dependency-injection boundary.
2. `09_Validation/tools/capture_market_snapshot_production_readonly.py`
   - Imports and directly instantiates `EnvironmentSecretProvider`.
   - Passes that object to `KiwoomTokenIssuer`.
   - Also owns Production OAuth/REST calls and SQLite persistence; it is a prohibited runtime test target in this workstream.
3. `10_Ops/scripts/run_rest_shadow_series.ps1`
   - Reads REST credentials directly from process environment before launching the capture tool.
   - Launches `capture_market_snapshot_production_readonly.py` with the production acknowledgement flag.
   - This wrapper is also prohibited from execution during offline implementation/validation.
4. `10_Ops/scripts/Ops.Common.ps1`
   - Shared operations helpers include safety gates and process/runtime filesystem helpers.
   - No need to modify the shared helper for Provider selection.

## Minimal integration design
- Keep the existing `SecretProvider` protocol and `KiwoomTokenIssuer` constructor unchanged.
- Reuse the provider-selection factory from PR #103 rather than duplicating provider logic.
- The selector currently exists only on PR #103's feature branch. Before implementation, reconcile its exact source dependency into the authorized implementation branch; do not change PR #103 or merge it.
- For a later, separately authorized implementation, prefer adding a CLI option (default `environment`) to the Python consumer entrypoint and construct the selected provider once before constructing `KiwoomTokenIssuer`.
- Keep default behavior backward compatible: environment variables remain the default provider.
- Windows Credential Manager remains explicit opt-in only; no automatic fallback.
- Never print or persist credential values.
- Do not read credentials during provider selection/construction; reads occur only when token issuance requests them.
- The PowerShell wrapper's environment-presence pre-check conflicts with non-environment providers. A later implementation must either pass provider choice through and conditionally validate only the environment provider, or remove/restructure that check without weakening safety. This requires a separate testable change, not a broad Ops refactor.

## Proposed implementation allowlist (for separate authorization only)
1. `09_Validation/tools/capture_market_snapshot_production_readonly.py`
   - Add provider-choice argument and factory wiring only.
2. `10_Ops/scripts/run_rest_shadow_series.ps1`
   - Pass explicit provider choice through; avoid reading/logging credential values; preserve existing environment-default behavior.
3. `08_Tests/unit/validation/test_runtime_secret_provider_wiring.py`
   - Offline mocked tests for default environment selection, explicit Windows selection, no construction-time reads, fail-closed behavior, and wrapper argument propagation (where practical without executing Production capture).

No other files are pre-approved. Any need to touch additional files requires a revised scope note.

## Required offline validation for implementation
- Unit tests only, with monkeypatched provider readers and process-launch boundaries.
- Assert no OAuth, HTTP transport, production endpoints, Credential Manager native calls, real environment secrets, DB writes, or Gateway process startup.
- Verify default `environment` behavior preserves the current environment variable names.
- Verify unknown provider selection fails closed.
- Verify Windows provider selection does not silently fall back to environment variables.
- Static diff allowlist and `git diff --check`.
- Do not invoke the operational wrapper or the Production capture tool for validation.

## Explicitly prohibited
- Running `09_Validation/tools/capture_market_snapshot_production_readonly.py`.
- Running `10_Ops/scripts/run_rest_shadow_series.ps1`.
- OAuth / REST / Production API requests.
- Real credential access or credential registration/modification.
- SQLite/database initialization or writes.
- Gateway start/restart, collector/scheduler execution, real orders.
- GitHub Actions.
- Changes to Main, PR #94, or PR #103; no merges, retargeting, or draft-state changes.

## Gate
This branch records design and scope only. Runtime integration implementation is **not started**. Proceed only after explicit approval of this exact allowlist and constraints.
