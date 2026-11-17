# N2-E Provider Source-Time Runtime Validation — 2026-11-17

## Result

**PARTIAL — SAME-PHYSICAL-DB PASS; PROVIDER SOURCE-TIME DELIVERY FAIL-CLOSED**

This checkpoint records the second bounded Production read-only capture and its direct Shadow Consumer observation. It does not claim N2-E operational acceptance.

## Scope and safety

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Candidate branch: `integration/n2e-credential-provider-source-time-20261116`
- Runtime candidate worktree: `D:\\chatgpr\\AI-Kiwoom-Gateway-PR99-Identity-Verify-20261117`
- Main DB: `D:\\chatgpr\\AI-Kiwoom-Gateway\\runtime_data\\market_capture\\market_raw.sqlite3`
- Shadow Consumer PID: `7752`, loopback port `18767`
- Existing Adapter and Main Consumer were not restarted.
- No Main changes, merge, Actions, or order execution.
- `read_only=true`, `execution_enabled=false`, `production_requests_enabled=false` in Consumer diagnostics.
- Source-Time policy was not relaxed; `received_at` was not substituted for Provider Source-Time.

## Writer run

- Manifest: `runtime_data/validation/n2e_writer_source_time_20261117T021000Z/manifest.json`
- Session: `market-snapshot-production-0a0b1586-7e09-49f5-9a17-5eacaacc5580`
- Writer exit code: `0`
- Manifest status: `MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS`
- Environment: `PRODUCTION`
- Database identity: `1E8F739C:000100000005CE81`
- Six captures persisted:
  - 201 — KOSPI `ka90005`
  - 202 — KOSPI `ka20001`
  - 203 — KOSPI `ka10051`
  - 204 — KOSDAQ `ka90005`
  - 205 — KOSDAQ `ka20001`
  - 206 — KOSDAQ `ka10051`
- Manifest explicitly records `payload_content_readback=false`, `provider_return_code_verified=false`, `direct_runtime_auto_promotion=false`.

## Database evidence

Read-only SQLite query reported:
- `RAW_COUNT=18`
- `MAX_SEQUENCE=206`
- `NEW_CAPTURE_ROWS=6`

All six new rows had:
- `source_time = NULL`
- `source_time_quality = MISSING`
- `transport_status = HTTP_200`

Their `received_at` values were between `2026-11-17T02:10:03.931457+00:00` and `2026-11-17T02:10:04.731201+00:00`. These are delivery timestamps and are not accepted as Provider Source-Time.

## Shadow Consumer evidence

Diagnostics after polling:
- Shadow PID `7752` remained running.
- `cursor=206`
- `rows_seen=6`
- `source_time_checked_rows=0`
- `source_time_unverified_rows=6`
- `rows_rejected_unverified_source_time=6`
- `rows_rejected_stale_source_time=0`
- `source_time_invalid_rows=0`
- `database_identity_handshake_status=MATCH`
- observed and expected DB identity: `1E8F739C:000100000005CE81`
- poller `last_error=MarketCaptureIngestionError`
- ingestor `captures_seen=6`, `events_ingested=0`, `captures_failed=6`
- ingestor `last_error=freshness gate rejected capture`
- read-only and execution-disabled flags remained in force.

## Gate assessment

| Gate | Result |
|---|---|
| Writer bounded Raw persistence | PASS |
| Writer/Consumer same physical DB identity | PASS |
| Shadow reads new persisted rows | PASS |
| Exact Provider Source-Time present | FAIL — MISSING on all six |
| Source-Time freshness <= 300 seconds | NOT EVALUABLE — no source timestamps |
| Event ingestion | FAIL-CLOSED — 0 ingested |
| N2-E operational acceptance | NOT PASSED |

This is not a stale-time rejection. It is missing Provider Source-Time metadata. The fail-closed policy behaved as configured.

## Next minimal investigation

Inspect the candidate branch's capture metadata construction and Source-Time extraction path for the three endpoints (`ka90005`, `ka20001`, `ka10051`):
1. Identify whether the upstream response actually supplies a documented provider timestamp field.
2. Trace whether the collector/parser maps that field into `source_time` and sets `source_time_quality=EXACT`.
3. Determine whether the current six Raw rows omit it because the API payload has no authoritative timestamp, the endpoint-specific parser does not map it, or the storage metadata path drops it.
4. Add no synthetic timestamps and do not use `received_at` as a substitute.
5. Do not rerun Production Writer until a source-level fix or a clearly identified endpoint limitation is established and separately approved if another Production capture is required.

No runtime process restart is authorized or needed for this checkpoint. Preserve DB, WAL/SHM, manifests, logs, worktrees, branches, and existing process state.
