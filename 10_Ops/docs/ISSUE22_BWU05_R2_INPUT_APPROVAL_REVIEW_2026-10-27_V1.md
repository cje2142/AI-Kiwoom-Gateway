# Issue #22 — BWU-05 R2 Input Provenance and Cursor Review (2026-10-27 KST)

Status: **DESIGN REVIEW COMPLETE — R2 BLOCKED / NO INPUT APPROVAL**.
Repository: `cje2142/AI-Kiwoom-Gateway`
Documentation branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.

## Scope completed in this stage

The current decision request, runtime acceptance/authorization packet, grouped-run manifest, BWU-05 checklist, and BWU-05 R1 technical review were fetched from the documentation branch. GitHub code search was attempted for Raw SQLite / `start_after_sequence` / `max_age_sec` and `SQLiteMarketCapturePoller` references; it returned no indexed matches. A no-match search result is not evidence that no source references exist; it is not used to invent a path or cursor.

The retrieved design packet and manifest explicitly state:
- No real Raw SQLite DB path is approved.
- No explicit non-negative start cursor is approved.
- `max_age_sec` has no approved concrete value.
- Production DB content must not be copied or dumped.
- Read-only metadata validation cannot begin until a real path and access scope are approved.
- The unchanged maximum freshness is 300 seconds. Existing 600-second cadence is incompatible; 240 seconds remains unapproved.
- No local batch is authorized at this stage.

## R2 input-gate matrix

| Gate | Current status | Required operator input / review evidence |
|---|---|---|
| Real Raw SQLite path | BLOCKED / NOT PROVIDED | Exact path from responsible operator, owning environment, provenance/source SHA, and explicit read-only inspection scope |
| Existence and schema metadata | NOT RUN | After path approval only, read-only metadata report for existence/schema and required timestamp/sequence metadata; do not copy DB or dump row contents |
| Access mode | NOT APPROVED | Evidence that inspection is read-only and does not create, modify, or migrate the DB |
| `start_after_sequence` | BLOCKED / NOT APPROVED | Exact non-negative sequence chosen by the owner, evidence of its provenance, and reviewer approval; no implicit backfill |
| `max_age_sec` | BLOCKED / NOT APPROVED | Exact positive value plus proof that the freshness rules enforce the unchanged 300-second ceiling using the agreed time semantics |
| Timestamp semantics | BLOCKED / NOT APPROVED | Meaning and timezone of source timestamp and `received_at`, precedence rules, and handling of missing/degraded timestamps |
| Cadence compatibility | BLOCKED | 600 seconds remains incompatible with 300-second freshness; 240 seconds remains a proposal. Need the R1 review plus session and request/OAuth budgets before choosing a cadence |
| Input freshness at run time | NOT PROVEN | Only an approved, scoped, read-only metadata check can establish input metadata. Historical normalization is not current freshness proof |

## Recommended operator decisions

1. **Do not guess the Raw DB path.** The operator/environment owner should provide the exact existing path and state whether it is production or synthetic/validation data. Prefer synthetic data for offline checks where it is sufficient; this does not authorize substitution of a synthetic path for future production approval.
2. **Do not guess the starting cursor.** Have the DB/data owner supply a reviewed, non-negative `start_after_sequence` tied to documented sequence provenance. If that evidence is unavailable, leave unset and remain blocked.
3. **Do not independently select `max_age_sec` or cadence.** Keep the 300-second ceiling unchanged and require timestamp/received_at semantics and session/request/OAuth budgets to be reviewed together. A boolean waiver cannot fix the 600s-vs-300s mismatch.
4. **When approved, keep the check metadata-only and read-only.** No DB copy, row dump, write, migration, provider/OAuth call or service lifecycle action.

## Exit criteria for R2

R2 may be marked COMPLETE only after the exact path, provenance, read-only scope, metadata evidence method, cursor, max-age value, timestamp semantics, freshness compatibility and reviewer/date are recorded. If any one is missing, R2 remains BLOCKED.

## Next single task

Request the actual input path/provenance from the environment owner and an explicit cursor/max-age decision from the responsible reviewer. Once received, append evidence references and re-evaluate the gate. Do not run local commands until R1–R3 and R4 entry approval pass.

## Guardrails

- No GitHub Actions.
- No merge, PR retarget, `main` change, or Issue #22 closure.
- No local commands, Consumer start/restart, HTTP/provider/OAuth calls, Production DB content access, database copy/write, config/process/service/port/PID changes.
- Keep capture disabled; `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false` remain required.
- Keep historical `events_rejected=198` unresolved unless original per-event evidence is retrieved.
