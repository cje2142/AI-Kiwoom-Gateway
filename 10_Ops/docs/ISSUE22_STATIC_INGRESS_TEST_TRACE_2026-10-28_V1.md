# Issue #22 — Static Market Ingress and Existing-Test Trace (2026-10-28 KST)

Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Inspected source ref: `cc4d749c024caf7a659a876cbb8f28470c81b33b` (recorded main snapshot; not proof of loaded runtime source)  
Issue #22: OPEN  
Mode: GitHub-only, read-only source/test inspection. No local checkout, runtime, database, HTTP, provider/OAuth, or GitHub Actions.

## 1. Existing test evidence inspected

### `08_Tests/unit/consumer/test_market_rest_bridge.py`
GitHub blob: `8d3c439f9de1127955f414d45e1692b759182d60`

Existing tests cover:
- endpoint-to-event mapping for KOSPI and KOSDAQ: `ka90005 → PROGRAM_FLOW`, `ka20001 → MARKET_INDEX_BREADTH`, `ka10051 → MARKET_INVESTOR_FLOW`;
- missing source timestamp behavior for `ka20001` / `ka10051` (received-at-only freshness and PARTIAL quality);
- rejection of unknown endpoint, missing lineage, naive received_at, and provider error;
- fail-closed behavior when the ingestor has no freshness gate or the freshness gate rejects a capture;
- successful partial snapshot after a capture passes the freshness gate;
- complete composite snapshot from all three components;
- explicit poller start sequence, read-only poller path, distinct captures with identical payload, and payload integrity mismatch;
- diagnostics endpoint returns HTTP 200 / `DISABLED` when no capture DB is configured.

These are synthetic/unit tests. They prove the code's expected behavior for their fixtures, not that a live process was configured with a DB or that historical responses came from this revision.

### `08_Tests/unit/consumer/test_market_runtime.py`
GitHub blob: `a2ca28639c31d2c5f6eb2b4595212abd66b5c6ac`

Existing tests cover latest-source-time selection over row index, degraded readiness when market components are missing, and blocked event behavior preserving the last snapshot while readiness becomes HOLD.

### `08_Tests/unit/consumer/test_market_snapshot_batch2.py`
GitHub blob: `cb6ef2a2c7306edaa2c840f68ebd9531c12324b2`

Existing test demonstrates that three market event types populate the composite snapshot and bundle while the bundle remains DEGRADED under degraded gates.

### `08_Tests/integration/test_market_consumer_api.py`
GitHub blob: `469d5aa3671580c24d753d2546a64432834aa607`

Existing integration tests verify that after a synthetic PROGRAM_FLOW event is ingested, the market snapshot and bundle endpoints return 200 and the WebSocket publishes degraded state.

### `08_Tests/integration/test_consumer_api.py`
GitHub blob: `abd1ed4b43b8c905d354277f07b62b3849593baf`

The generic API test verifies unknown stock snapshot is 404, but this is not direct evidence of the historic market endpoint's actual process/source.

## 2. Static ingress wiring findings

- `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py` blob `4114662d8a9710a722aff8b6dbc66c7225c17495` normalizes persisted Raw rows into market event types. The poller opens the DB with SQLite `mode=ro` and `PRAGMA query_only = ON`, requires a real existing DB, a positive max age, and explicit non-negative cursor.
- `09_Validation/tools/run_consumer_api.py` blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` only constructs and starts the market poller when `--market-capture-db` is supplied with the required options. Default is `None`; absent DB argument sets poller and ingestor to `None`.
- `04_Core/src/ai_kiwoom_gateway/consumer/app.py` blob `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1` has the diagnostics route and returns HTTP 200 / `DISABLED` / `market_capture_db_not_configured` when poller or ingestor is missing.
- The market snapshot route returns 404 when `ConsumerRuntime.market_snapshot()` is `None`. The runtime reads its in-memory `_market` dictionary. An accepted market component can create a partial snapshot; all three components are not required for a snapshot to exist.
- Market events are `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, and `MARKET_INVESTOR_FLOW`. The ingestion path can fail to produce a snapshot if no events reach the runtime, all events are blocked, malformed, or rejected as non-newer/duplicate. The specific historic cause is unknown.

## 3. Findings and gaps

**Supported conclusion:** The recorded main source contains a market snapshot route and an optional Raw-capture ingress path. If the market-capture DB option is absent, that path is not started. The diagnostics route in this source returns 200/DISABLED in that state, while the snapshot route can return 404 when no in-memory snapshot exists.

**Not proven:** the exact source revision and target that returned the historical diagnostics 404; whether market-capture DB was configured at the time; whether the DB had eligible fresh rows; whether each historical event passed normalizer/quality/freshness gates; and the cause of historical `events_rejected=198`.

**Test gap (static coverage observation only):** inspected tests validate the normalizer, poller, gates, synthetic runtime and API behavior in isolation. They cannot establish live process identity/configuration or explain a past runtime response. Do not add another synthetic test or diagnostic PR before the source/runtime correlation gate is resolved.

## 4. Decision and next step

- This GitHub-only static/test trace is **COMPLETE** for the scoped inspection.
- Operational root cause remains **NOT PROVEN**; E1–E12 recovery remains **NOT PROVEN**.
- The recent read-only PowerShell preflight reported `NO_LISTENER` on TCP port 18766; log SHA-256 `554C229706053353956F951CAB6546B5A9CECB72F65417FCEA82AC371938BA2A`; result JSON SHA-256 `104258066EBCD9B8F01B92C1C0ADF057D94271344C0B9FEFC1833E51F55A3197`. This point-in-time evidence does not prove historical source identity.
- Because no listener exists, the bounded five-GET observation is currently blocked. Do not start/restart Consumer to create a target.
- Next major stage: pause code/test expansion and resolve the runtime evidence gate through a user-approved, safe environment declaration/identity packet. If the user chooses not to perform runtime work, continue only with bounded GitHub static comparison and preserve the unknowns; do not fabricate runtime facts.
- When a runtime target exists again, any observation still requires separate exact approval and an identity check first.

## 5. Immutable guardrails

No GitHub Actions; no `main` change; no PR merge, retarget, or state changes; no Issue closure; no access or mutation of canonical `D:\\chatgpr\\AI-Kiwoom-Gateway`; no service/process/port/PID/config/firewall changes; no HTTP/provider/OAuth calls; no DB access; no capture activation. Preserve P1–P10, 300-second maximum freshness, READ_ONLY, `execution_enabled=false`, `orders_authorized=false`, capture disabled.
