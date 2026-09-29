# Ops Foundation Batch 3 — Market-close Long Shadow + Metrics Persistence Fix

Date: 2026-09-29
Result: **OPENAPI LONG PASS / REST REVIEW ROOT-CAUSED / FIX VERIFIED**
Base run chain: `20260929_105323_chain_67dc6c5d`

## Stage 1 — Repeat 30-minute Combined Production Shadow

Run: `20260929_105323_repeat30m_bcd2416d`

- Combined verdict: PASS
- OpenAPI+ Shadow: PASS
- REST series: PASS
- duration: 1800.897 sec
- samples: 109 / 109 READY
- realtime events: 11,959
- trade / orderbook: 3,980 / 7,979
- disconnect / overflow / truncation: 0 / 0 / 0
- REST probes: 4 / 4 PASS
- bounded REST market-data requests: 24
- ExecutionEnabled: false
- OrdersAuthorized: false
## Stage 2 — Long Combined Production Shadow to 15:45

Run: `20260929_112330_to_close_fe3541dc`

OpenAPI+ operational result: **PASS**

- actual duration: 15,690.77 sec
- about 4 h 21 m 31 s
- samples: 945
- READY samples: 945 / 945
- realtime events: 107,802
- trade events: 37,318
- orderbook events: 70,484
- process-down samples: 0
- endpoint-failure samples: 0
- disconnect samples: 0
- overflow samples: 0
- truncation samples: 0
- realtime age average: 0.9937 sec
- realtime age max: 8 sec
- stop type: GRACEFUL
- execution safe: all samples
- automatic recovery: disabled
Resource evidence:

- adapter CPU max: 0.086%
- consumer CPU max: 0.031%
- adapter working set max: 120,774,656 bytes
- consumer working set max: 55,214,080 bytes
- runtime_data growth: 11,104,457 bytes
- SQLite growth: 7,077,888 bytes

REST long-series result: **REVIEW_REQUIRED**

- duration: 15,692.061 sec
- probes attempted: 28
- passed: 27
- failed: 1
- failed probe: #9 at elapsed 4,803.04 sec
- probes #10 through #28 returned to PASS
- broker logical-error evidence: none established
- REST credentials persisted/logged: false

The Combined and Chain verdicts are REVIEW_REQUIRED because the REST series
correctly treats any failed probe as a review condition.
## Probe #9 root cause

The failed probe did not fail on a Kiwoom broker return code.

The traceback occurred after an HTTP response had been received, inside:

`RuntimeMetricsRecorder.record_rest_success()`

Failure:

`PermissionError [WinError 5]`

Operation:

`os.replace(temp_runtime_metrics_snapshot, process_runtime_metrics_snapshot)`

This is a Windows file-sharing / replace race in the internal Ops observability
snapshot. The observability exception propagated into the REST capture path and
terminated that probe.

Therefore this event is classified as:

**LOCAL OBSERVABILITY PERSISTENCE DEFECT**

and not as verified Kiwoom REST service failure.
## Hardening fix

`runtime_metrics.py` was changed so Ops metrics persistence is best-effort and
cannot terminate REST / SQLite / storage business paths.

The fix adds:

- unique temporary snapshot names
- bounded retry for transient PermissionError / Windows sharing conflicts
- retry delays: 0 / 10 / 20 / 50 / 100 ms
- cleanup of temporary files
- persistence failure isolation from market-data capture
- internal metrics:
  - snapshot_attempt_count
  - snapshot_success_count
  - snapshot_failure_count
  - replace_retry_count
  - consecutive_failure_count
  - last_error_code

Ops monitor / Shadow summaries now aggregate persistence retry/failure counters.
A real persistence-failure increment causes REVIEW_REQUIRED.
A transient conflict that succeeds on retry remains visible as retry evidence
without failing the market-data run.
## Verification

Targeted unit behavior:

- transient PermissionError retry: PASS
- persistent persistence failure does not break REST counter path: PASS
- recovery after persistence failure: PASS
- temporary-file cleanup: PASS

Focused regression:

- 21 PASS

Full Gateway regression:

- 218 PASS
- existing Starlette/httpx deprecation warning only

Windows contention stress:

- runtime snapshot writes attempted: 3,000
- REST success counters retained: 3,000
- snapshot success: 2,999
- intentionally aggressive reader contention produced 1 persistence failure
- replace retries observed: 1,742
- writer exit: 0
- reader exit: 0
- leftover temp files: 0

This stress result confirms the critical safety property: even under extreme
snapshot contention, observability persistence failure no longer terminates
the REST/data path.
## Decision

The 2026-09-29 market-close run remains REVIEW_REQUIRED as historical evidence;
it is not retroactively rewritten to PASS.

However:

- OpenAPI+ 4 h 21 m runtime stability gate passed.
- The only REST-series failure was root-caused to local observability persistence.
- The defect is fixed and regression-tested.
- Frozen market-data contracts were not changed.
- Execution / order capability remains disabled.

Next active-market gate:

**Run a fresh Combined Production confirmation with the fixed recorder and
require metrics_persistence_failure delta = 0.**

Automatic recovery remains disabled.
Realtime stale thresholds remain provisional.
