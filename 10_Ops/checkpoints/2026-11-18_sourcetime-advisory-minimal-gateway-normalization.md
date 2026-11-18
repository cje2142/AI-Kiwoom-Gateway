# Source-Time Advisory Consolidation and Minimal Gateway Normalization — 2026-11-18

Status: PARTIAL / NOT PROVEN — NO SOURCE-TIME POLICY RELAXATION

## 1. Consolidated conclusion (Gemini + ChatGPT)

- Keep the frozen 300-second Provider Source-Time freshness threshold and EXACT-only gate.
- Missing, malformed, ambiguous, future, stale, or non-authoritative timestamps remain fail-closed.
- Never substitute `received_at`, local date, request date, or capture completion time for Provider Source-Time.
- Do not combine `ka90005.cntr_tm=HHmmss` with request date. Keep the field only in immutable Raw payload until an authoritative row-date/event-time contract exists.
- `ka20001.tm_n=HHmmss` and `ka10051` (no response timestamp field) likewise cannot currently supply capture-level EXACT Provider Source-Time.
- `ka10079`/`ka10080` stock chart and `ka20004`/`ka20005` sector chart timestamps are chart/tick/bar candidates, not automatic substitutes for Program Flow, Index Breadth, or Investor Flow. Their full date format, timezone, tick-vs-bar semantics, bar boundary, and ordering/latest-row contract must be established before any independent chart-time ingestion can be considered.
- Distinguish Event-Time, Bar-Time, Observation-Time, and Received-Time. This is a data-contract distinction, not a method to manufacture Event-Time.
- Existing unsupported endpoints may remain persisted as immutable Raw/diagnostic evidence but are not delivered through the N2-E EXACT Event-Time gate.

## 2. GitHub evidence reviewed read-only on 2026-11-18

### Issue #82 — source-time design
- Endpoint-by-endpoint timestamp provenance required.
- EXACT semantics only; missing/invalid/ambiguous/future timestamps fail closed.
- 300-second threshold unchanged.
- `received_at` is distinct and cannot be renamed Source-Time.

### Issue #87 — operating handoff and scope
- Gate B evidence search is optional/non-blocking for non-live work: one bounded check of existing retained evidence; if unavailable, stop and record EVIDENCE_UNAVAILABLE / NOT PROVEN.
- Continue non-live minimum normalization work; operational Writer/OAuth/Market Capture/DB/N2-E live acceptance still require their separate approvals.
- Preserve Main, PRs, local dirty/untracked files, worktrees, databases, WAL/SHM, logs and artifacts.

### PR #98 — exact current candidate
- State Draft/Open/Unmerged.
- HEAD: `d7dcef3de6c8e41d2c6eee8c22107ceb61778f81`.
- The candidate removes request-date + `cntr_tm` inference from the ka90005 normalizer.
- Consumer accepts Source-Time quality EXACT only; DERIVED_DATE, MISSING and RECEIVE_TIME_FALLBACK are rejected.
- Diagnostics separately count unverified Source-Time rejections.
- Focused tests encode fail-closed behavior and prove a recent `received_at` does not permit delivery.
- Read-only patch review confirms these semantics; no source changed in this checkpoint.

### PR #99 — credential-provider candidate
- State Draft/Open/Unmerged.
- Current HEAD: `8ec54250ca16ca1cf78b9a94fc20a1b1c7a2ba66`.
- Existing code validation is recorded against code SHA `65dad5089f36cd52e291b473532c49f1c6e317a7`: Windows/Python 3.13.15 focused suite 65 passed. Current HEAD adds checkpoint documentation after that code SHA; do not describe this as live operation validation.
- Existing 2026-11-17 evidence already records Writer–Shadow Consumer physical SQLite identity MATCH and six rows read, but all six Source-Time values were MISSING and none was ingested. Do not repeat this identity test.

### PR #90 — conflicting candidate
- State Draft/Open/Unmerged.
- HEAD: `71435ee16fb0aa445a528512cb547b0642017f00`.
- Its description proposes ka90005 request-date + cntr_tm as DERIVED_DATE for the 300-second gate. This conflicts with Issue #82 and PR #98's current EXACT-only design. Do not use PR #90 as Source-Time acceptance evidence. No PR changes or merge performed.

## 3. Current implementation finding

Read-only PR #98 source inspection:
- `market_rest_bridge.py` supports only `ka90005`, `ka20001`, and `ka10051` normalizers.
- The Poller reads persisted Raw captures only and applies the EXACT-only Source-Time gate.
- Unsupported Source-Time rows are rejected; `received_at` is separately retained.
- No independent Observation-Time/reference-table delivery route is implemented in the inspected candidate.
- Adding a new observation route would be separate product/schema/API work and is not required to preserve the current fail-closed N2-E contract.

## 4. Minimal work decision

1. Keep PR #98 Source-Time behavior as the policy-correct candidate; do not modify or merge it in this task.
2. Keep PR #99 as an unmerged credential-provider candidate; do not retrieve credentials or run Writer.
3. Keep PR #90 unmerged and do not use its DERIVED_DATE behavior as an acceptance path.
4. Do not introduce ka10080/ka20005 chart sources into existing market REST events.
5. Do not implement a new Observation-Time pipeline merely to make current N2-E counters nonzero.
6. Continue only with existing non-live, read-only verification of basic Gateway requirements. Any code change must be limited to an already-required defect with a confirmed test and exact branch/HEAD; no speculative refactor.

## 5. Next required step

Before any local action, perform one bounded GitHub-only review of the existing basic Gateway normalization prerequisites outside N2-E:
- Identify the next already-existing failing or unverified basic requirement in the approved handoff, excluding Gate B expansion and N2-E live operation.
- Reuse previous PASS evidence; do not rerun successful validation.
- If no code defect is identified, do not manufacture work. Return the single smallest operator-side read-only verification needed, as one PowerShell block.
- No HTTP probes, process lifecycle, service changes, API/OAuth/provider calls, operational DB read/write/attach, Market Capture activation, GitHub Actions, Main change, PR merge/retarget, or cleanup.

## 6. Governance and explicit non-claims

- Main unchanged.
- PR #98/#99/#90 unchanged, unmerged and unretargeted.
- No GitHub Actions executed.
- No REST/OAuth/credential/Writer/operational DB operation executed.
- No Adapter or Consumer lifecycle change executed.
- No new Observation-Time data path implemented.
- N2-E and integrated Gateway basic normalization are NOT COMPLETE.
- Existing Writer–Shadow DB identity PASS must not be confused with Source-Time freshness or accepted delivery.
