# Issue #22 — BWU-05F Retained Startup/Deployment Evidence Review (2026-10-28 KST)

Status: **GitHub-only review complete; E1 remains BLOCKED / UNKNOWN.**
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.

## Objective

Check whether already-retained GitHub records identify the exact source SHA and active configuration hash tied to Consumer PID 4116's recorded process start, without local commands, more HTTP, database access, process interaction, service lifecycle, or configuration changes.

## Evidence reviewed

1. Tracking-branch BWU-05E note `ISSUE22_BWU05E_RUNTIME_IDENTITY_EVIDENCE_REVIEW_2026-10-28_V1.md`, blob `4125de849dea9bb1920ca9588e5a0c4bc3573e2d`.
2. Tracking-branch static ingress trace `ISSUE22_STATIC_INGRESS_TEST_TRACE_2026-10-28_V1.md`, blob `57400d11da779617e590cee4652684760b789017`.
3. Issue #22 retained handoff comment [#6465486104](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6465486104), which records:
   - PID record path `runtime_data/ops/pids/consumer.json`;
   - PID 4116 and start time `2026-10-28T08:37:30.5997923+00:00`;
   - launcher command `run_consumer_api.py --bind 127.0.0.1 --port 18766`;
   - startup/request log path `runtime_data/ops/logs/consumer_manual_20261028_173728_stdout.log`;
   - config summary `execution_enabled=false`, `orders_authorized=false`, Consumer/Adapter enabled.
4. Issue #22 bounded observation comment [#6466181451](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6466181451), including the launcher hash and five endpoint results. These were user-transcript values, not a retained source/config identity manifest.
5. GitHub code searches for the exact startup log path, PID record path, and source/config identity fields returned no indexed results. Code search covers the default branch and is not a complete inventory of local runtime artifacts.

## Findings

- A retained Issue comment names a local startup log and PID record and gives a process start timestamp. It says the log records startup and requests, but the actual log and PID-record bytes were not available in the reviewed GitHub artifacts for this step.
- No reviewed retained artifact binds PID 4116's same start time to an immutable application source SHA, imported module paths/content, and active configuration hash.
- The launcher SHA-256 `9A8F4FC42206913A301E4BFAF4B0217FE10E6282FF50B3A7D4C127C92005184B` fingerprints the launcher file at preflight only. It is not a hash of already-loaded Python modules and does not identify the full active configuration.
- The tracking-branch/main source and static ingress trace describe candidate behavior, not the exact modules loaded by PID 4116. The diagnostics 404 remains inconsistent with the reviewed route contract, but source mismatch is still a hypothesis, not a proven root cause.
- The retained startup metadata therefore does **not** close E1. This conclusion is bounded to the GitHub-retained evidence reviewed; it does not claim that no additional local log or deployment artifact exists.

## Decision

**BWU-05F COMPLETE for GitHub-only retained-evidence review; E1 BLOCKED / UNKNOWN; recovery NOT PROVEN.**

Do not repeat the consumed five-GET observation. Do not run local commands in this stage, inspect process memory, attach a debugger, add an identity endpoint, instrument source, alter configuration, or restart Consumer.

## Minimum next step

Before any new runtime evidence collection, obtain a separate explicit approval for one grouped, read-only local evidence packet using the canonical path `D:\\chatgpr\\AI-Kiwoom-Gateway`. That future packet may only inventory already-retained PID/start metadata, startup log and deployment/config metadata, with paths, timestamps, and hashes; it must not issue HTTP, read database contents, expose secrets, change files/processes/configuration, or restart services. First verify that the specific files exist and are in scope. If the packet still cannot bind the loaded app/modules and active config to PID 4116's start, record E1 blocked and ask for a separate decision before considering any new identity mechanism. No local command is authorized by this note.

## Guardrails

No GitHub Actions; no `main` change; no PR merge/retarget/state change; no Issue closure; no DB/provider/OAuth access; no process/service changes; no capture activation; no order execution. Preserve P1–P10, the 300-second freshness ceiling, READ_ONLY, `execution_enabled=false`, `orders_authorized=false`, and capture disabled.
