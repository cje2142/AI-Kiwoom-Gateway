# Issue #22 — I-11 Source/Data Owner Evidence Packet Template (2026-10-27 KST)

Status: **REQUEST TEMPLATE ONLY — NOT AN APPROVAL OR EXECUTION AUTHORIZATION**

Repository: `cje2142/AI-Kiwoom-Gateway`  
Documentation branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local checkout to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Related issue: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22

## Purpose

Collect the minimum non-secret evidence needed to re-evaluate Interview I-11. I-11 remains **B — DEFER SOURCE ACCESS** until the accountable source/environment owner supplies a complete packet and an independent reviewer records a dated decision. Completing this template does not authorize any database read, local command, HTTP/API/OAuth operation, service lifecycle action, configuration change, capture activation, data copy, migration, or runtime test.

## Owner response — complete every field

Copy this section into the review response. Use a role/team identifier rather than personal contact details where possible. All evidence references must be non-secret, access-controlled references or sanitized document IDs.

1. **Environment classification (choose exactly one):** `synthetic` / `validation` / `production`  
   Classification evidence reference:
2. **Source/run provenance:** exact logical source identifier and run/job identifier (do not include credentials, tokens, private payloads, raw DB rows, or unsanitized connection strings):  
   Evidence reference that binds the source to the named run:
3. **Accountable owner:** role/team responsible for the source and the basis for their authority:
4. **Proposed inspection purpose:** what question the metadata-only inspection must answer:
5. **Explicit metadata-only read scope:** identify the permitted metadata fields/categories and the excluded content. Do not state “entire database” or an unbounded scope:
6. **Read-only assurance:** identify the approved mechanism/policy that prevents writes, schema changes, migrations, copies, dumps, exports and backfills. State how the assurance was reviewed; do not execute a test here:
7. **No-copy/write/migration evidence:** non-secret policy or review reference and a short explanation:
8. **Source/run retention and evidence handling:** approved evidence destination/reference and applicable retention rule; if unknown, write `BLOCKED`:
9. **Owner decision:** `approve proposed metadata-only scope for review` / `defer` / `reject`  
   This is input to a separate gate review only; selecting approve does not itself authorize execution.
10. **Independent reviewer:** role/team and review date (YYYY-MM-DD):
11. **Known limitations or unresolved risks:** list explicitly; use `none evidenced` only when the owner has actually reviewed for them.

## Acceptance checklist (reviewer use)

Mark each item `PASS`, `FAIL`, or `BLOCKED`, with a non-secret evidence reference:

- [ ] Environment classification is explicit and backed by evidence.
- [ ] Exact logical source/run provenance is unambiguous and backed by evidence.
- [ ] Accountable owner and authority are explicit.
- [ ] Inspection purpose is narrow and specific.
- [ ] Metadata-only fields/categories and exclusions are enumerated.
- [ ] Read-only/no-copy/no-write/no-migration assurance is evidenced.
- [ ] Evidence handling and retention references are approved or explicitly blocked.
- [ ] Independent reviewer and date are present.
- [ ] No credentials, tokens, raw payloads, Production DB contents, private URLs/secrets, or personal data were attached.
- [ ] Scope does not imply HTTP/API/OAuth calls, local commands, service start/restart, capture activation or database access without separate authorization.

**Acceptance rule:** any missing, ambiguous, contradictory, unsupported, or secret-bearing item means **I-11 remains B / BLOCKED**. Do not infer source identity/path/scope from historical use. Do not attach Production data or raw payloads to GitHub.

## Separate-gate constraints

Even a complete and accepted I-11 packet only allows the team to consider the next documented approval gate. It does not override:
- R1–R3 source/runtime, cursor, timestamp, request-budget, calendar, stop-policy, ownership and freshness evidence requirements;
- the R4 cross-gate review and exact separate execution authorization;
- the immutable maximum freshness of 300 seconds;
- official P1–P10 rules;
- capture disabled, `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false`.

No local PowerShell batch is authorized by this template. Once all required gates pass and exact local work is separately authorized, local work must be grouped into one operator-invoked PowerShell batch targeting a fresh isolated clone/worktree while preserving the canonical checkout and all historical artifacts.

## Current known consulting findings — do not overstate

Historical records report payload integrity 6/6 PASS; normalization 4 PASS / 2 FAIL (both `ka90005`); four emitted events without `source_time`; six `received_at` age estimates around 88,482 seconds (~24.6 hours), beyond the 300-second ceiling; and a focused `tzdata` / `Asia/Seoul` resolution failure in a historical normalization environment. These are not proof of Consumer 404 root cause or end-to-end recovery. `events_rejected=198` remains unexplained without the original per-event evidence.

Issue #22 remains OPEN. Consumer 404 cause and E1–E12 end-to-end recovery remain **NOT PROVEN**.

## Decision audit record (to be appended only after review)

- Packet received date:
- Reviewer role/date:
- Result: `ACCEPTED FOR NEXT-GATE REVIEW` / `DEFERRED` / `REJECTED`
- Missing/failed items:
- Interview/ledger/Issue references updated:
- Exact next gate:
- Confirmation that no execution authorization was implied:
