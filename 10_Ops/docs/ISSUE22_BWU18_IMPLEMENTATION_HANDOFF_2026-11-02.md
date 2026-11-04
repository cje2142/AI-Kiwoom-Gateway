# Issue #22 — BWU-18 Verifier Implementation Handoff (2026-11-02)

## Status

**Implementation candidate complete on an isolated GitHub branch; Windows local validation and execution against the approved run remain pending.**

This is an offline verifier only. It does not repair source timestamps, alter capture records, invoke Kiwoom, or operate Consumer/Adapter processes.

## Source and scope

- Existing design: ISSUE22_BWU18_SOURCE_TIME_CURSOR_VERIFIER_DESIGN_2026-10-30.md (design commit 94c0eb8d85b739867b9ab2897fa1e8d08b142782).
- BWU-17 capture harness HEAD: 970672f78e880e51c73372f63deeb5e422b6446f.
- BWU-17 base HEAD: 83c9c7f97f02aebcf8805272fe3d0b09189aebe0.
- Implementation branch: validation/issue22-bwu18-source-time-cursor-20261102.
- Parent commit: BWU-17 harness HEAD above.
- Changed files:
  1. 09_Validation/tools/verify_issue22_bwu18_evidence.py
  2. 08_Tests/unit/validation/test_issue22_bwu18_source_time_cursor_verifier.py
  3. this handoff record.

## Verifier behavior

1. Requires the exact new BWU-17 run root, manifest, raw SQLite DB and bwu18-approval-record.json. It validates the approval reference, harness/base revisions, approved time window, run-root identity and six endpoint scope.
2. Requires exactly six distinct KOSPI/KOSDAQ × ka90005/ka20001/ka10051 manifest pairs. Numeric JSON return_code=0 is strict; Boolean true and string "0" are rejected.
3. Opens only the run-root raw.sqlite3 through SQLite URI mode=ro, sets PRAGMA query_only=ON, matches manifest capture IDs and store sequences, checks request context, payload SHA-256 and byte length, and verifies that the DB bytes are unchanged after reading.
4. Checks store sequence uniqueness/order without assuming contiguous sequence numbers. Collector sequence values must be non-negative JSON/SQLite integers.
5. Replays the existing endpoint normalizers offline:
   - ka90005: independently reconstructs every row timestamp from request date + raw cntr_tm in Asia/Seoul, compares it exactly with the normalizer output, checks source/receive/completion ordering, and evaluates the latest timestamp for each market against the unchanged 300-second limit at the explicitly recorded observation time.
   - ka20001 and ka10051: require normalizer source_time=None / source_time_quality=MISSING; the report classifies both as UNVERIFIED.
6. The Raw layer currently stores all six rows with source_time_raw=NULL, source_time=NULL, source_time_quality=MISSING. This is reported separately from normalized ka90005 DERIVED_DATE; it is not silently treated as a normalizer result.

## Expected classification for the supplied run

Based on the operator-provided raw rows:
- manifest/persistence and cursor lineage may pass if all offline verifier checks pass;
- both ka90005 market timestamps should be approximately 10:00:00 KST;
- use 2026-11-02T10:01:56.465678+09:00 as the observation time for this capture audit (the last recorded capture_completed_at among the six records), not the later time at which the verifier is reviewed;
- ka90005_source_time_gate should pass at that capture observation time (approximately 116.466 seconds age), subject to all other checks;
- ka20001_source_time_gate=UNVERIFIED;
- ka10051_source_time_gate=UNVERIFIED;
- all_markets_fresh_input_gate=NOT_PROVEN.

The above are expected outcomes from the provided rows, not a substitute for running the verifier. The report and local test log must be retained before recording BWU-18 as executed.

## One grouped Windows validation run

Use a fresh isolated clone under D:\chatgpr; do not use or clean the canonical D:\chatgpr\AI-Kiwoom-Gateway checkout. Run the one focused synthetic test file, then invoke the verifier against only the new BWU-17 run. The PowerShell handoff command is supplied in the project continuation message and must verify the exact PR head, base ancestry, three-file scope and git diff --check before tests.

The operator must create the approval sidecar with FileMode.CreateNew (no overwrite) in the run root. Its values are:
- approval_id: issue22-comment-6566023059
- harness_head: 970672f78e880e51c73372f63deeb5e422b6446f
- base_head: 83c9c7f97f02aebcf8805272fe3d0b09189aebe0
- capture_branch: tooling/issue22-bwu17-window-0930-1100-20261102
- approved window: 2026-11-02T10:00:00+09:00 through 2026-11-02T10:10:00+09:00
- capture start from the harness log: 2026-11-02T10:01:52+09:00
- approved markets: KOSPI, KOSDAQ
- approved endpoints: ka90005, ka20001, ka10051
- read_only=true, execution_enabled=false
- expected_run_root: exact resolved run-root path.

The verifier report must be a new file; it refuses to overwrite an existing report. Preserve pytest stdout/stderr, verifier stdout/stderr, exit codes, exact HEAD, and the resulting report.

## Guard rails

- No GitHub Actions.
- No main update, PR merge/retarget, or Issue closure.
- No Provider/OAuth/network call, new Production Capture, Consumer/Adapter launch or restart, endpoint query, order, DB write, schema initialization, checkpoint, vacuum, or repair.
- Do not alter the 300-second freshness ceiling.
- Never substitute received_at, capture_completed_at, or normalized_at for missing source time.
- ALL_MARKETS_FRESH_INPUT_GATE and Production Recovery remain NOT PROVEN under the current endpoint contracts.

## Completion gate

BWU-18 is complete only after:
1. exact pinned local validation passes;
2. verifier report is generated from the exact approved run;
3. DB hash before/after matches;
4. per-market endpoint results and limitations are recorded on this branch's Draft PR and Issue #22.

A successful verifier audit does not authorize or prove BWU-19 Consumer execution. BWU-19 still requires separate explicit runtime authorization and a dedicated isolated Consumer/DB/loopback port.

## Approved-run profile extension — 2026-11-04

A second exact approval profile is now allowlisted in the verifier for the newly completed BWU-17 one-shot capture. This is an additive run identity only; it does not alter endpoint contracts, source-time semantics, the 300-second limit, or any runtime authorization.

- Approval reference: Issue #22 comment `6619865816`.
- Capture date: `20261104`.
- Approved window: `2026-11-04T10:15:00+09:00` through `2026-11-04T10:25:00+09:00`.
- Harness HEAD: `970672f78e880e51c73372f63deeb5e422b6446f`.
- Base HEAD: `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`.
- Capture branch: `tooling/issue22-bwu17-window-0930-1100-20261102`.
- Exact RunRoot: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-KG-Issue22-FreshInput-Harness-20261104T011519Z-77abc3cf`.
- Operator-reported invocation start: `2026-11-04T10:15:07+09:00`.

The verifier now accepts only the two explicitly allowlisted approval profiles (2026-11-02 and 2026-11-04). The new profile is checked against its exact approval ID, date, window, branch, harness/base pins, six markets/endpoints, run-root identity and safety flags. It does not accept arbitrary dates or windows.

For the 2026-11-04 run, create `bwu18-approval-record.json` in the exact RunRoot using create-new semantics (never overwrite). Set `capture_started_at` to the operator-reported invocation time above and include `capture_date_kst=20261104`. Derive the verifier's `observed_at` from the maximum `capture_completed_at` among the six capture IDs using a separate SQLite read-only/query_only connection; do not use the later review wall clock. The verifier itself independently checks DB integrity and before/after hash equality.

The exact new run must be audited offline only. No provider/OAuth/network request, Consumer/Adapter endpoint probe or lifecycle operation is authorized by this profile.

