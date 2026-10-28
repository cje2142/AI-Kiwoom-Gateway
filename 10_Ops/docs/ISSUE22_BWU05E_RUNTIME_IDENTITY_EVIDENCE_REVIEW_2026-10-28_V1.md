# Issue #22 — BWU-05E Runtime Identity Evidence Review (2026-10-28 KST)

Status: **GitHub-only review complete; runtime source identity remains BLOCKED / UNKNOWN.**
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.

## Objective

Determine whether the already recorded five-GET observation and repository source evidence are sufficient to identify the exact Python app/module revision loaded by Consumer PID 4116, without another HTTP request, local process interaction, DB access, configuration change, service lifecycle action, or new test.

## Evidence reviewed

- Consumer app source blob: `04_Core/src/ai_kiwoom_gateway/consumer/app.py`, `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1`.
- Consumer runner source blob: `09_Validation/tools/run_consumer_api.py`, `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`.
- Market capture bridge source blob: `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`, `4114662d8a9710a722aff8b6dbc66c7225c17495`.
- User transcript: PID 4116, command line naming `run_consumer_api.py --bind 127.0.0.1 --port 18766`; launcher SHA-256 `9A8F4FC42206913A301E4BFAF4B0217FE10E6282FF50B3A7D4C127C92005184B`; five GET results and their evidence hashes are recorded in the ledger/handoff.
- GitHub code-search queries for `BUILD_SHA`, `source_revision`, `git_commit`, `__version__`, `runtime_identity`, `market-ingest diagnostics`, and `startup logger` returned no indexed matches. This search result is not proof that no such mechanism exists anywhere in the repository or runtime.

## Finding

The available launcher fingerprint identifies the launcher file as hashed at preflight; it does **not** prove the contents already loaded into PID 4116, the exact imported Python module paths/contents, active config values, or which market poller/ingestor objects were created when the process started.

The reviewed app exposes no source/build identity in the five observed responses. The diagnostics path is absent from the observed runtime's response surface (404), while the reviewed app source defines it and would return 200 even when the poller/ingestor are absent. This strengthens the route/source mismatch hypothesis but cannot uniquely prove it.

The market snapshot 404s prove only that neither requested snapshot was returned at observation time. They do not distinguish a missing/unconfigured poller, absent eligible/fresh input, rejected events, no in-memory market state, or a different loaded implementation.

**Decision: E1 remains BLOCKED / UNKNOWN.** There is no sufficient GitHub-only evidence to identify the loaded runtime source revision. Do not label a likely explanation as a confirmed root cause.

## Minimum future evidence needed

Use already-retained evidence first. If it is insufficient, the next evidence collection must be separately planned and authorized, with one grouped local run for the relevant stage. It must not repeat HTTP or inspect DB contents.

1. Capture the full current process command line, executable path, process start time, and launcher file path/hash/last-write time together in one timestamped read-only evidence packet.
2. Establish whether an independently retained startup log or deployment manifest records the exact imported app/module paths and immutable source revision/config hash for that same process start. If no such record exists, explicitly record that the process's loaded Python module contents cannot be proven from ordinary process metadata alone.
3. Do not treat the current on-disk launcher hash as a substitute for loaded-module identity. Do not inject code, attach a debugger, inspect process memory, restart the service, change configuration, add a build endpoint, or make a source change as part of this evidence step.
4. If existing evidence cannot establish the loaded revision, request a separate decision on a minimal, safe future identity mechanism. Any source instrumentation, restart, endpoint request, or configuration change requires its own scope and approval.

## Guardrails and next action

- No additional HTTP requests; the previous five-GET authorization is consumed.
- No local commands in this GitHub-only step; no DB/content access, provider/OAuth call, capture activation, process/service action, or order execution.
- No GitHub Actions, `main` change, PR merge/retarget/state change, or Issue closure.
- Preserve P1–P10, the 300-second freshness ceiling, READ_ONLY, `execution_enabled=false`, `orders_authorized=false`, and capture disabled unless separately approved.
- Next major step: review whether any existing retained startup/deployment evidence can close E1. If not, keep E1 blocked and ask for a bounded, separately approved evidence method; do not add speculative tests or a PR.
