# Issue #22 — I-11 제한적 메타데이터 범위 제안서 (2026-10-28 KST)

Status: **PROPOSAL FOR NEXT-GATE REVIEW ONLY — NOT AN APPROVED ACCESS ALLOWLIST**

Repository: `cje2142/AI-Kiwoom-Gateway`  
Branch: `docs/issue22-stepwise-plan-20261026`  
Issue: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22  
Decision basis: project authority approved option A only to consider a narrowly bounded metadata-only scope at the next gate review. See [policy interview](ISSUE22_BWU05_R3_POLICY_INTERVIEW_2026-10-27_V1.md).

## 1. Purpose and current boundary

This document proposes the smallest staged scope for review. It does not authorize any local command, file-system inspection, database open/read, HTTP/API/OAuth request, test, service action, configuration mutation or capture activation.

**Current disposition stays I-11 B — DEFER SOURCE ACCESS.** The actual source/environment owner packet and independent reviewer/date are still required. Do not use this proposal as a substitute for owner evidence.

## 2. Phase A — owner-supplied evidence only (proposed first step)

Request the responsible source/environment owner to provide these as non-secret document references or sanitized values, without accessing the underlying database or running commands:

1. Environment class: `synthetic`, `validation` or `production`, with evidence reference.
2. Logical source identifier and run/job identifier; no credentials, private path details or connection strings.
3. Source revision/commit SHA and configuration revision/hash, if the owner can substantiate them.
4. Accountable owner role/team and authority evidence.
5. A statement of the intended future metadata inspection question and the exact candidate categories requested.
6. Existing policy/reference demonstrating read-only and no-copy/no-write/no-migration controls; do not perform a test to generate such evidence.
7. Evidence destination/retention policy reference; write `BLOCKED` if unknown.
8. Owner decision for *next-gate review only* and independent reviewer role/date.

**No data source is opened or queried in Phase A.** Unknown values stay `BLOCKED`; do not guess or fill from historical logs.

## 3. Phase B — candidate source metadata, only for later review

The following is a candidate menu, not an allowlist. Each item would require the owner to identify the exact source and approved field/scope, an independent reviewer to assess risk, and R1–R3/R4 plus a separate precise access authorization before any inspection is considered.

- Store type and schema/version identifier.
- Schema structure only: table/view/index names and column names/types, provided the owner/reviewer confirms that even this metadata is within the approved scope.
- Non-secret provenance of a source/run reference and the artifact that binds it to the approved code/config identity.
- If later justified for the specific 404 investigation, a separately bounded request for aggregate run metadata may be proposed, but **no sequence values, timestamp values, event counts, market values, record contents or payload-derived values are approved by this document**.

No Phase B item may be queried now. No actual DB path is included here or to be inferred.

## 4. Explicit exclusions

Always excluded from this proposal unless an independent future process expressly authorizes a different scope (and current project constraints remain in force):

- Raw database rows, raw event payloads, market/account content, or full data exports.
- Credentials, tokens, keys, private connection strings or secrets.
- Database copy, dump, export, migration, schema change, backfill, write or repair.
- Any provider API/OAuth/token call, HTTP probe, service/process/port/PID/firewall action, service start/restart, or capture activation.
- Local commands, scripts, tests or changes to the canonical checkout.

## 5. Acceptance / rejection criteria

Reviewer marks each applicable item PASS / FAIL / BLOCKED and cites non-secret evidence:
- Environment and source/run identity are explicit and independently traceable.
- Accountable owner authority is evidenced.
- Scope is finite, exact and metadata-only; exclusions are explicit.
- Read-only/no-copy/no-write/no-migration controls are evidenced.
- Evidence destination/retention is approved or explicitly `BLOCKED`.
- Owner decision and independent reviewer role/date are present.
- No secret-bearing or private/production-content material is attached.
- The decision is explicitly limited to next-gate review; it is not execution authorization.

Any missing, contradictory, ambiguous, unsupported or secret-bearing item leaves I-11 B/BLOCKED. Even a fully accepted packet only allows separate R1–R3/R4 review. It does not authorize execution.

## 6. Current gate status and invariants

- I-11: `B — DEFER SOURCE ACCESS`
- R1: `PARTIAL / BLOCKED`
- R2/R3: `BLOCKED`
- R4: `NOT READY`
- R5 local PowerShell: `NOT AUTHORIZED`
- R6 HTTP observation: `NOT AUTHORIZED`
- R7 E1–E12 recovery: `NOT PROVEN`
- R8 final completion: `NOT READY`

Keep official P1–P10 unchanged; maximum freshness 300 seconds; capture disabled; `READ_ONLY`; `execution_enabled=false`; `orders_authorized=false`. No GitHub Actions; no `main`/PR changes or merges/retargets; Issue #22 stays open. Preserve canonical local checkout `D:\\chatgpr\\AI-Kiwoom-Gateway` and all historical artifacts.

## Next big work unit

Obtain Phase A owner-supplied evidence packet using the existing request/template. Review it field-by-field. If complete, ask the owner/reviewer to define an exact finite Phase B allowlist and conduct R1–R3/R4 gate review. Prepare a single grouped PowerShell batch only after the relevant gates pass and a separate exact execution authorization is recorded. No runnable PowerShell command is issued by this proposal.

Consumer snapshot 404 root cause and E1–E12 end-to-end recovery remain **NOT PROVEN**.
