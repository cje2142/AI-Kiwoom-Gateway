# N2-E Writer–Consumer physical SQLite identity proof — 2026-11-17

## Scope
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Candidate branch: `integration/n2e-credential-provider-source-time-20261116`
- PR: #99 (Draft/Open/Unmerged at last recorded check)
- No Main change, PR merge, GitHub Actions, Gateway restart, or real order/trade activity.
- Existing Adapter and Main Consumer were left untouched.

## Writer production Raw persistence — PASS
- Candidate worktree: `D:\\chatgpr\\AI-Kiwoom-Gateway-PR99-Identity-Verify-20261117`
- Candidate HEAD observed: `65dad5089f36cd52e291b473532c49f1c6e317a7`
- Writer blob verified against remote PR branch: `b69f865d26f4c2853040b9ecaedc4d9d71d5f612`
- Writer exit code: 0
- Manifest:
  `runtime_data/validation/n2e_writer_20261117T015302Z/manifest.json`
- Manifest status: `MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS`
- `environment=PRODUCTION`, `read_only=true`, `execution_enabled=false`, `payload_content_readback=false`
- Six captures all reported `PERSISTED`:
  - KOSPI: `ka90005` sequence 101, `ka20001` sequence 102, `ka10051` sequence 103
  - KOSDAQ: `ka90005` sequence 104, `ka20001` sequence 105, `ka10051` sequence 106
- Writer physical main DB identity:
  `1E8F739C:000100000005CE81`
- Read-only DB counts: Raw capture 6 -> 12; capture sessions 2 -> 3.

## Shadow Consumer same-physical-file handshake — PASS
- Shadow Consumer PID: 7752
- Bind: `127.0.0.1:18767`
- Candidate worktree runtime capture directory is a Junction to the canonical Main repo `runtime_data/market_capture`.
- `os.path.samefile(Main DB, candidate DB)=True`
- Manifest DB canonical path matched: `True`
- Runner options:
  - `--disable-openapi-bridges`
  - `--market-capture-db runtime_data/market_capture/market_raw.sqlite3`
  - Writer manifest above
  - `--market-capture-start-after-sequence 106`
  - `--market-capture-max-age-sec 300`
- Diagnostics:
  - `status=READ_ONLY_CAPTURE_INGEST_ENABLED`
  - `database_identity_handshake_status=MATCH`
  - Writer expected identity = Consumer observed identity = `1E8F739C:000100000005CE81`
  - `database_identity_observations=3`
  - `read_only=true`, `read_only_database=true`
  - `production_requests_enabled=false`, `execution_enabled=false`
- Final marker: `N2E_SHADOW_IDENTITY_HANDSHAKE=PASS`
- Logs:
  `runtime_data/validation/n2e_shadow_consumer_20261117T020124Z/consumer.stdout.log`
  `runtime_data/validation/n2e_shadow_consumer_20261117T020124Z/consumer.stderr.log`

## Interpretation / limits
- Proven: the PR #99 Writer and PR #99 Shadow Consumer opened the same physical SQLite main file, using OS physical file identity rather than path-only comparison.
- Not proven: new market-event delivery, freshness acceptance, or operational source-time passage.
- Shadow health reported `READY_NO_DATA` and `rows_seen=0`. This is consistent with starting at cursor 106 to avoid replay of the 12 existing historical captures; no new Raw rows arrived after that cursor during the observed run.
- Source-Time remains fail-closed: only exact authoritative Provider Source-Time within 300 seconds can pass; `DERIVED_DATE`, missing and receive-time fallback remain rejected.
- N3/N4/N5 acceptance gates remain separate and unproven by this handshake.

## Current runtime
- Shadow Consumer PID 7752 was running at the end of the captured PowerShell output.
- Existing Adapter/Consumer processes were not restarted or reconfigured.
- Preserve DB, WAL/SHM, manifests, logs, worktrees, and existing dirty state.
- PR #99 remains a candidate; this evidence does not authorize merge or Main changes.
