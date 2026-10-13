# AI-Kiwoom-Gateway — Follow-up Backup (2026-10-14)

## Scope
Additive documentation checkpoint only. No product source changes, no runtime changes, no PR mutation, no main-branch update, no merge, and no GitHub Actions run.

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Prior documented checkpoint commit: `7f06cb324ce380bafabf06acd5d5a69c77827191`
- Authorized local root remains `D:\\chatgpr\\AI-Kiwoom-Gateway` only.

## Samsung Electronics / stock route HTTP 404 — status UNRESOLVED
The existing review backup records the intended read-only Adapter GET routes:
- `/stocks/realtime/status`
- `/stocks/realtime/latest`
- `/stocks/realtime/events?after_sequence=N&limit=...`

Source review recorded these routes as handled with HTTP 200, while historical operator-provided runtime observations reported HTTP 404. Current GitHub search did not return a direct match for the Samsung/404 wording. Therefore this checkpoint does **not** claim that the Samsung Electronics call's 404 has been fixed.

Possible stale executable/source mismatch remains a hypothesis, not a proven root cause. Earlier operator-supplied metadata for the process-associated executable showed timestamp 2026-10-02 and SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`; this session did not re-read that binary or establish its identity against a trusted build artifact. Do not execute, replace, rebuild over, restart, or reconfigure the live Adapter to investigate.

Safe next evidence required: operator-run, sanitized, GET-only output from the existing local process showing the exact URL/path, HTTP status, response body, and which host/port was queried. Do not send secrets, account identifiers, or other sensitive values. Do not guess a new endpoint or use a live stock subscription as a diagnostic.

## Windows Adapter isolated build attempt — FAILED, self-test NOT RUN
The operator's recent local build attempts failed with duplicate generated assembly attributes (CS0579), including `TargetFrameworkAttribute`, assembly metadata attributes, and `TargetPlatformAttribute`. The diagnostic `ResolveReferences` log showed generated C# files under the project-local nested path `05_Adapters/kiwoom_openapi_windows/_validation/adapter-selftest/obj/Release/net6.0-windows/win-x86` included in the SDK default `Compile` items. This supports the diagnosis that the nested validation `obj` tree is being globbed as source input.

- No executable was produced by these failed attempts.
- `--self-test` was **not** run.
- Do not report the Adapter build/self-test as passing.
- Existing project `bin/Release/net6.0-windows/win-x86` output was not to be touched or overwritten.
- Preserve all existing validation artifacts; do not delete or overwrite them.

A future retry, if approved, should use a fresh output/intermediate directory strictly under the authorized repository root (outside the Adapter project's default source glob) and explicitly exclude `**/_validation/**` from `DefaultItemExcludesInProjectFolder`. Check the proposed fresh path does not already exist before creating it. Stop immediately on another build failure; only run `--self-test` if a fresh executable was successfully produced at that exact new path.

## Existing validation evidence and limits
- Prior operator-reported focused Python regression run at source HEAD `39ca811ac3b03920797fdef1d4fd0cb536615d69`: 49 passed, 0 failed, 1 existing Starlette/httpx deprecation warning in 0.61s.
- Documentation-only commit `7f06cb3...` did not change product code.
- GitHub combined status lookup for `7f06cb3...` returned no status records; no hosted check is claimed for this commit.
- The 49-test result does not verify the current live Adapter executable, OCX callbacks, live stock subscriptions, or production readiness.

## Preserved boundaries
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- GitHub Actions quota is exhausted; do not run Actions.
- Do not modify/merge `main`; keep open draft PRs unchanged.
- Do not stop/restart/modify live Adapter or Consumer; no Kiwoom login, realtime subscription, TR/capture, or order path.
- Do not change continuity behavior, DQ weights, canonical event v0.1 contract, Consumer entrypoint, or unknown FID semantics 1314–1316 without explicit approval.
- Four protected untracked directories must not be opened, enumerated, modified, moved, or deleted:
  - `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
  - `AI-Kiwoom-Gateway-PR6-Validation/`
  - `AI-Kiwoom-Gateway-local-preserve-20261013/`
  - `_backups/`
