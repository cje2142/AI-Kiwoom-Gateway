# Issue #22 — BWU-18 Source-Time and Cursor Evidence Verifier Design (2026-10-30)

## Status

**Stage B — DESIGN REVIEW COMPLETE; IMPLEMENTATION / RUN NOT PERFORMED.**

This document defines an offline verifier for a future, newly created, approved BWU-17 run only. It does not authorize Provider/OAuth calls, Production Capture, Consumer lifecycle, or access to historical/partial databases.

## Pinned evidence contract

- BWU-17 approved one-shot capture candidate: PR #63 exact HEAD `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`.
- Required candidate baseline: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`.
- Six allowlisted pairs: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`.
- One OAuth token request maximum; six Provider requests; no retry.
- Freshness maximum remains 300 seconds. Receipt time is not source-time evidence.
- Only a newly created run-scoped DB/manifest/log set from the approved run may be considered. Never open, inspect, copy, or reuse historical stale/partial DBs.

## Source facts verified against current GitHub main

1. Raw Capture v0.1 includes `capture_id`, `store_sequence`, `collector_id`, `collector_sequence`, `source_endpoint`, `market`, `source_time_raw`, `source_time`, `source_time_quality`, `received_at`, `capture_completed_at`, `request_context`, payload hash and validation metadata.
2. `ka90005` normalizer derives `source_time` from request-context `date` plus payload row `cntr_tm` (`HHMMSS`) in `Asia/Seoul`; it emits `source_time_quality=DERIVED_DATE`. The code comment explicitly says structurally derived demo time is not wall-clock freshness evidence.
3. `ka20001` and `ka10051` normalizers emit `source_time=None` and `source_time_quality=MISSING`; their notes state that response source time is unavailable and receipt time is used for current runtime ingestion freshness.
4. The production capture script's manifest `summary` records response return code and selected endpoint fields/row counts. It does not itself certify source-time freshness.
5. The strict PR #63 harness validates a numeric zero return code and the exact six-item market/endpoint set; `FRESH_INPUT_GATE=NOT_PROVEN` remains the correct interpretation after manifest PASS.

## Verifier input and isolation

Input is the exact new run root containing `manifest.json`, `raw.sqlite3`, and harness/capture logs. The verifier must:
- Require an explicit run-root argument; resolve it and reject a canonical checkout path.
- Require a run marker/pinned PR #63 HEAD and matching approved run identity in a sidecar evidence record.
- Refuse any path identified as historical, partial, stale, or reused; do not search for a fallback database.
- Open the new DB using SQLite URI `mode=ro` and set `PRAGMA query_only=ON`; never initialize schema, write, checkpoint, vacuum, or repair.
- Read only rows belonging to the one manifest session/run and exact six expected market/endpoint pairs.
- Keep credentials out of process arguments, stdout, diagnostics and evidence.
- Never perform network calls, OAuth, Provider, Consumer, Adapter, or process lifecycle operations.

## Required checks

### Gate 0 — run identity and manifest integrity
- Exact six distinct market/endpoint pairs, no duplicate or extra pair.
- Each item `PERSISTED`, manifest status PASS, Boolean `read_only=true`, Boolean `execution_enabled=false`, Boolean auto-promotion=false.
- `summary.return_code` must be a numeric JSON scalar equal to zero; reject strings (including `"0"`) and Booleans.
- Match each manifest `capture_id` and `store_sequence` with exactly one raw row; no ambiguous match.
- Verify payload SHA-256 and byte length against the stored raw payload and raw row metadata.
- Require complete Raw Capture fields and allowed source/channel/endpoint/market identity.

### Gate 1 — cursor and sequence lineage
- Require integer, non-negative `store_sequence` and `collector_sequence`; reject strings, Booleans and nulls.
- For the six rows, `store_sequence` must be unique and strictly increasing in capture order; do not assume contiguous values unless the allocator contract and capture evidence prove that requirement.
- `capture_id` must be unique and join exactly to the manifest row; `session_id` must match the single fresh run.
- Verify expected endpoint/market mapping and request context: KOSPI/KOSDAQ market codes, `ka90005` request date/market, `ka20001` market plus aggregate `inds_cd` (001/101), `ka10051` market plus exactly one aggregate row (001/101) where the payload semantics require it.
- Retain gaps/duplicates as explicit diagnostics; never infer or silently reset a cursor. No durable checkpoint is assumed.

### Gate 2 — timestamp provenance and validity
- Parse timestamps as timezone-aware ISO-8601 values; reject naive, malformed, impossible or future timestamps.
- Record `source_time_raw`, `source_time`, `source_time_quality`, `received_at`, `capture_completed_at`, request-context date and payload `cntr_tm` separately.
- For `ka90005`, independently reconstruct expected KST timestamp from request date + raw `cntr_tm` and require exact agreement with normalized `source_time`. Reject rows with absent/invalid raw time or inconsistent normalization.
- Check source_time <= received_at <= capture_completed_at within a documented small clock-skew tolerance; a violation is a hard fail. The tolerance must be a named verifier constant, not an inferred extension of the 300-second freshness limit.
- For `ka20001` and `ka10051`, source time remains MISSING / UNVERIFIED. Do not substitute `received_at`, `normalized_at`, capture wall time, or session time as source time.

### Gate 3 — 300-second freshness
- Evaluate only the `ka90005` source-time rows against a verifier observation time explicitly recorded as KST/UTC with an offset; calculate age from source_time, not received_at.
- PASS only when age is between 0 and 300 seconds inclusive for each required `ka90005` market row, subject to the timestamp ordering check.
- Negative age/future source time or age >300 seconds is FAIL.
- No freshness PASS may be emitted for `ka20001` / `ka10051` under the current source contracts. Aggregate all-six Fresh Input Gate must remain **NOT_PROVEN / UNVERIFIED** until those providers expose independently verifiable source time or a formally reviewed alternative source-time contract is approved. No policy change is implied.

## Output contract

Write a new verifier report beside the run evidence only after explicit implementation authorization; the design phase creates no files or DB changes. The report should contain:
- verifier version and source revision;
- run identity and exact input file hashes;
- manifest integrity result;
- per-market/endpoint capture, cursor, timestamp provenance and freshness results;
- explicit PASS / FAIL / UNVERIFIED / NOT_PROVEN states and reason codes;
- zero credential values and zero payload disclosure beyond approved allowlisted fields.

Overall classification:
- `CAPTURE_MANIFEST_PASS` is not equivalent to `SOURCE_TIME_FRESHNESS_PASS`.
- `KA90005_SOURCE_TIME_GATE=PASS|FAIL` is market-specific.
- `KA20001_SOURCE_TIME_GATE=UNVERIFIED`.
- `KA10051_SOURCE_TIME_GATE=UNVERIFIED`.
- `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN` under current normalizer contracts, even if all six requests persist successfully.

## Synthetic test matrix (no production DB or network)

1. Valid six-item synthetic manifest + six synthetic raw records.
2. Missing/extra/duplicate capture pair and duplicate capture_id.
3. Manifest/raw capture_id or store_sequence mismatch.
4. Duplicate, negative, non-integer, Boolean or string sequence.
5. Sequence ordering inversion and sequence gap (diagnostic, not automatically failure unless evidence contract is violated).
6. Payload SHA-256 / byte-length mismatch.
7. Nonzero, missing, string `"0"`, Boolean `true` return code.
8. Naive, malformed, impossible, future and out-of-order timestamps.
9. `ka90005` raw `cntr_tm` vs request date / normalized source_time mismatch.
10. `ka90005` source age exactly 0, 300, and 301 seconds.
11. `ka20001` / `ka10051` MISSING source_time must remain UNVERIFIED even when received_at is recent.
12. Cross-market contamination: KOSPI request context with KOSDAQ raw/normalizer mapping and vice versa.
13. Missing or duplicate aggregate sector row in `ka10051`; wrong aggregate code in `ka20001`.
14. SQLite read-only mode refuses attempted writes; verifier creates no schema and does not mutate DB bytes.

## Stage B review disposition

**PASS — design only.** The evidence model is sufficiently specified to implement an offline verifier later, but the current data contract cannot prove source-time freshness for all six requested inputs. This limitation must remain visible rather than being hidden by receipt-time substitution.

No code, workflow, local file, DB, PR, branch, or main ref was changed in Stage B. No GitHub Actions or runtime/network operation was used. Stage C may prepare the isolated Consumer acceptance checklist, but it must retain the source-time limitations above and remain dependent on a future valid BWU-17 run plus separate runtime authorization.
