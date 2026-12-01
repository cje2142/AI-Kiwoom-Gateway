# Stock Realtime Offline Test Gap Assessment and Minimal Work Split

Date: 2026-12-01
Status: SOURCE REVIEW COMPLETE / TEST EXECUTION NOT PERFORMED / IMPLEMENTATION NOT AUTHORIZED

Related design: `09_Validation/STOCK_REALTIME_TRANSPORT_CONTRACT_CONTINUITY_DESIGN_2026-12-01.md`
Review baseline: current `main` source tree inspected read-only.

## 1. Executive result

The repository already has broad stock Consumer Bridge unit/integration coverage. Do not duplicate these tests or rewrite the continuity mechanism. No pytest or .NET tests were executed in this review; source inspection is not a test PASS.

Existing coverage includes 0B/0D normalization, tip-start and retained replay, overflow and empty-overflow latching, sequence jumps, duplicate rejection, poison-event blocking, explicit retry release, runtime-ingest exception blocking, deterministic rejection/cursor behavior, RESET_REQUIRED DQ gating, and snapshot/feature protection.

## 2. Existing test mapping

| Design requirement | Existing test(s) | Assessment | Minimal action |
|---|---|---|---|
| 0B/0D mapping and unsupported RealType rejection | `test_openapi_stock_bridge.py::test_normalize_stock_adapter_events_preserves_pending_verification_gate` | Valid mapping covered; negative unsupported type case not confirmed | Add negative case only if absent after exact inspection |
| Duplicate sequence | `test_stock_bridge_duplicate_sequence_is_rejected_without_reingestion` | Covered | None |
| Out-of-order sequence | Duplicate/lower-than-cursor coverage appears, but a distinct lower out-of-order case is not clearly isolated | Partial | Add separate assertion only if meaningful gap confirmed |
| Sequence jump | `test_stock_bridge_detects_sequence_gap_even_without_overflow_flag`; `test_gap_event_can_advance_snapshot_under_current_degraded_policy` | Covered | None |
| FIFO exact capacity and capacity+1 | C# source defines 4096 capacity; no C# queue boundary test established in reviewed list | Not established | Add test against `StockRealtimeEventStore` itself if a C# test harness exists |
| dropped-through and query overflow boundary | Bridge tests simulate overflow; C# store boundary behavior only source-inspected | Partial | C# boundary test, not a Python imitation |
| Tip-start vs retained replay | `test_stock_bridge_initialization_default_intentionally_starts_at_latest`; `test_stock_bridge_initialization_replay_policy_starts_at_oldest_minus_one`; continuity variants | Covered | None |
| Empty response with overflow | `test_stock_bridge_overflow_with_empty_events_latches_discontinuity`; `test_overflow_with_empty_poll_latches_reset_without_fabricating_event` | Covered | None |
| RESET_REQUIRED remains latched | overflow/replay continuity tests above | Covered for tested scenarios | None |
| Malformed event blocks cursor and later events | `test_stock_bridge_does_not_advance_cursor_when_normalization_fails`; `test_poison_event_blocks_cursor_and_later_events_until_explicit_retry` | Covered | None |
| Runtime-ingest exception blocks cursor | `test_stock_bridge_does_not_advance_cursor_when_runtime_ingest_raises` | Covered | None |
| Deterministic rejection advances cursor | `test_stock_bridge_tracks_runtime_rejections_and_moves_cursor_past_them` | Covered | None |
| Baseline reinitialization without backfill | No explicit baseline acceptance/reset mechanism surfaced in Bridge API/test inventory | Not implemented/not covered | Requires approved reset contract; do not simulate unsupported API |
| Source-lineage mismatch rejected | No test found preventing legacy `KIWOOM_REST/WEBSOCKET` from being represented as OCX/HTTP lineage | Not covered, but schema is intentionally frozen | Test only after versioned lineage contract exists |
| Provider sequence not fabricated | Legacy evidence documentation states no provider sequence; Bridge-specific assertion not identified | Docs covered; code assertion not confirmed | Optional future contract test |
| Stream epoch change | Current Adapter event envelope has no explicit stream epoch/instance identifier | Not representable reliably today | Requires versioned event envelope and lifecycle contract |

## 3. Minimal work split

### M0 — Reuse current coverage

No code change. Retain existing tests for overflow latching, sequence-gap detection, blocked-event behavior, cursor retention, tip-start/replay policy, and PENDING_DIRECT_RUNTIME gating.

### M1 — Small test-only additions (candidate)

Add only when exact file inspection confirms absence:
1. Distinct lower out-of-order sequence case, separate from exact duplicate; assert no re-ingest, no cursor regression, and no continuity recovery.
2. Empty overflow followed by a later gap-free event; assert RESET_REQUIRED remains latched.
3. Unsupported RealType/unknown EventType rejection at `normalize_stock_adapter_event` boundary.
4. C# `StockRealtimeEventStore` boundary tests: 4096 entries retained; 4097th evicts exactly oldest; dropped-through equals evicted sequence; `overflow_detected` boundary is correct for cursors immediately before/at the dropped boundary.

These are test-only candidates. No implementation fix is pre-authorized. Test the C# store directly; do not substitute a Python fake for Adapter behavior.

### M2 — Contract prerequisites, not test-only

Do not implement until separately approved:
1. Stream epoch/Adapter instance identity, because AdapterSequence alone cannot distinguish a new process sequence domain.
2. Versioned source_channel/transport lineage for OCX/HTTP while leaving frozen v0.1 values untouched.
3. Explicit operator-authorized baseline acceptance/reset operation.
4. Sequential feature reset semantics plus audit record for the discontinuous interval.

Without M2, tests for epoch changes or reset acceptance would describe unsupported behavior.

### M3 — Separate local Windows verification

After proposed code/test changes are reviewed, the user runs focused Python tests against the exact branch HEAD on Windows. Run .NET x86 Adapter build/tests only if C# Adapter tests are added and a test harness exists. Record exact HEAD, commands, environment, and output. No GitHub Actions, Consumer restart, Adapter restart, live capture, or DB access.

## 4. Implementation boundary

This assessment does not authorize changes to `main`, merging PR #163, changing PENDING_DIRECT_RUNTIME/RESET_REQUIRED/DQ policy/frozen normalizers, adding a production reset endpoint, changing subscriptions, replaying or persisting production payload, restarting/reconnecting Adapter or Consumer, writing DB/WAL/SHM, or enabling execution/orders.

## 5. Recommended next action

Inspect the exact current Adapter test project/tree for an existing C# test harness and confirm the three small Python negative/edge cases above against full test bodies. Then create a separate test-only branch with only genuinely missing M1 tests. Keep M2 as a future versioned-contract task.

## 6. Files reviewed

- `08_Tests/unit/consumer/test_openapi_stock_bridge.py`
- `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`
- `08_Tests/integration/test_stock_runtime_ingestion.py`
- `08_Tests/unit/quality/test_realtime_quality.py`
- `08_Tests/unit/normalizer/test_realtime_0b_normalizer.py`
- `08_Tests/unit/normalizer/test_realtime_0d_normalizer.py`
- `04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py`
- `04_Core/src/ai_kiwoom_gateway/quality/realtime_common.py`
- `05_Adapters/kiwoom_openapi_windows/StockRealtimeEventStore.cs`
- `09_Validation/STOCK_REALTIME_TRANSPORT_CONTRACT_CONTINUITY_DESIGN_2026-12-01.md`