# Issue #22 — Normalization Work Policy (2026-10-27)

Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Status: working policy for controlled progress; it grants no execution approval.

## Purpose

Move Issue #22 toward a verified recovery while limiting each work unit to the smallest action supported by evidence. Preserve the current consulting conclusions, approved policies, and safety boundaries. When a bounded work unit cannot resolve the issue, stop and return to diagnosis/consulting before proposing broader implementation.

This document supplements the current Issue #22 ledger, BWU-05 entry-gate checklist, BWU-06 E1–E12 matrix, runtime authorization packet, and the 2026-10-27 deep-review prompt. If records conflict, do not silently overwrite earlier evidence: identify the discrepancy and have the responsible reviewer reconcile it.

## Governing principles

1. **Evidence before implementation.** Label material claims FACT, INFERENCE, UNKNOWN, RECOMMENDATION, or NEEDS APPROVAL. A candidate SHA is not the running SHA; an HTTP 404 is not a root-cause diagnosis; offline tests are not live recovery proof.
2. **One bounded objective at a time.** Each work unit must state its question, exact source/ref and files in scope, required evidence, entry criteria, stop criteria, and completion test before execution.
3. **No scope expansion to compensate for a blocker.** Missing identity, input, approval, or inconclusive results make the work BLOCKED or PARTIAL. They do not authorize a new subsystem, unrelated cleanup, a broader test campaign, extra provider calls, or changes to policy.
4. **Prefer the existing path.** First evaluate the existing read-only Raw capture → poller/ingestor → ConsumerRuntime path. Propose a new collector/supervisor only when evidence shows the current design cannot meet the unchanged contract and freshness requirements, and obtain a separate design review before implementation.
5. **Preserve approved invariants.** Keep P1–P10 and the 300-second maximum freshness unchanged; keep fail-closed handling, no automatic retries, READ_ONLY, execution/orders disabled, and official capture disabled until separately approved.
6. **Separate decisions from permissions.** I-01–I-05 are policy choices only. They do not authorize local execution, database access, provider/OAuth calls, collection activation, service lifecycle actions, or HTTP observation. I-06 remains a separate open decision until explicitly recorded.
7. **Keep work reviewable and reversible.** No changes to `main`, PR merges/retargets/state changes, Issue closure, GitHub Actions, or destructive cleanup under this policy. Preserve prior logs and evidence. Group any later approved local work into one isolated run for that stage; do not alter the canonical checkout.

## Work-unit lifecycle

### 1. Define

Before starting a unit, record:
- the single question it answers and why that answer is needed now;
- the approved source/ref and exact files or evidence sources;
- the smallest read or validation needed;
- the expected artifact and pass/partial/blocked/fail conditions;
- the authorization required, if any.

Do not repeat successful exact-head tests unless a source ref changes or a specific result requires targeted follow-up.

### 2. Execute only within the gate

Use the least-impact method that answers the stated question. GitHub-only review stays GitHub-only. Local/static validation, approved metadata-only DB inspection, service lifecycle work, provider/OAuth requests, and HTTP probes are separate scopes and require their applicable entry criteria and explicit authorization.

For any future local validation, require the approved source/config identity, approved inputs/cursor/max age, resolved freshness/cadence design, operations stop policy, and the applicable BWU-05 gate before preparing the single isolated grouped run. A loopback probe additionally requires a fresh preflight showing an already-running approved listener and separate explicit probe authorization. Never start or restart a service to make a probe possible.

### 3. Stop and report

Stop the current unit and record its exact result if:
- an entry approval or required input is missing;
- source/runtime/config identity cannot be independently established;
- evidence conflicts or the result is ambiguous;
- freshness, sequence, schema, storage, auth, or rate-limit conditions fail closed;
- the planned scope would need to grow to answer the original question safely;
- a security/privacy boundary or repository-integrity condition is at risk.

Use BLOCKED when a prerequisite or authorization is absent, PARTIAL when only a subset is established, and FAIL when an authorized check demonstrates a defined acceptance failure. Do not relabel a blocked attempt as a test failure or a pre-request tool initialization error as an HTTP result.

### 4. Decide: proceed narrowly or return to consulting

Proceed to the next planned unit only when the current unit's acceptance criteria pass and its evidence closes the named dependency.

Return to consulting before implementation or scope expansion when:
- a bounded attempt does not distinguish the remaining root-cause hypotheses;
- current source behavior contradicts the accepted design or an existing record;
- the proposed fix changes architecture, data contract, API behavior, ownership, cadence/freshness, retry policy, or operational authority;
- the existing pipeline appears unable to meet the 300-second freshness limit;
- a new component, recurring process, backfill, schema migration, additional endpoint, or broader production/runtime validation is proposed;
- the work would require overriding an invariant or inventing a source, cursor, quota, DB path, owner, retention duration, or approval.

The consulting return should summarize the unanswered question, evidence already gathered, hypotheses still open, the smallest discriminating next check, and any decision/approval needed. Do not start the expanded work while that review is pending.

## Recovery completion rule

Do not declare Issue #22 recovered or close it until the BWU-06 matrix has PASS evidence for every required E1–E12 gate within its authorized scope. At minimum, evidence must establish:
- approved source SHA/config and independent runtime identity match;
- approved capture-input provenance, schema/metadata, explicit cursor and justified positive max age;
- source-time/received-at semantics and a cadence design compatible with the unchanged 300-second maximum;
- approved bounded runtime evidence showing both market snapshots present, complete, and fresh, with diagnostics/rejection evidence interpreted within the current run;
- operational stop/monitoring/retention decisions and preserved isolated-run logs/repository integrity.

Historical `events_rejected=198` remains unexplained unless original event-level evidence exists. Do not use new counters to infer its cause retrospectively.

## Immediate next unit

The next single decision remains I-06: monitoring accountability and evidence-retention governance. Record the operator's explicit choice and any actual owner/storage details; do not infer them. This decision alone does not authorize execution. After that, re-evaluate the remaining R1–R3 blockers against the latest source and approval records before any local or runtime work.

## Change control

This is a planning and scope-control record, not an implementation specification or execution authorization. Amend it only when a new explicit operator decision or reviewed evidence changes the work policy; preserve the previous decision trail and keep the change limited to the affected section.
