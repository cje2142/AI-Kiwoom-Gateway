# N2-E REST payload Source-Time field assessment — 2026-11-17

## Result

**NO AUTHORITATIVE RESPONSE-GENERATION TIMESTAMP ESTABLISHED FOR THE SIX CAPTURES**

The existing persisted Raw payloads were inspected read-only. No new Production requests were made and no database/runtime state was changed.

## Evidence from persisted Raw rows

Database: `runtime_data/market_capture/market_raw.sqlite3`

Table: `raw_capture`

Rows inspected: `store_sequence=201..206`

All six rows retain:
- `source_time_raw=NULL`
- `source_time=NULL`
- `source_time_quality=MISSING`

Payload structures:

| Sequence | Endpoint | Response array | Observed time fields |
|---|---|---|---|
| 201 | ka90005 | `prm_trde_trnsn`, 86 rows | `cntr_tm=110900` in first row |
| 202 | ka20001 | `inds_cur_prc_tm`, 20 rows | `tm_n=111000` in first row; 52-week high/low dates also present |
| 203 | ka10051 | `inds_netprps`, 28 rows | No time-like field in first-row structure |
| 204 | ka90005 | `prm_trde_trnsn`, 58 rows | `cntr_tm=110900` in first row |
| 205 | ka20001 | `inds_cur_prc_tm`, 20 rows | `tm_n=111000` in first row; 52-week high/low dates also present |
| 206 | ka10051 | `inds_netprps`, 32 rows | No time-like field in first-row structure |

The values `cntr_tm` and `tm_n` are time-of-day fields attached to intraday data rows. The inspected payloads do not establish that either is the response-generation timestamp. The 52-week high/low date fields are historical price-extreme dates, not capture timestamps.

## Official specification cross-check

- Kiwoom official `ka10051` response describes `inds_netprps` and market/investor fields; no response-generation timestamp field was identified:
  https://openapi.kiwoom.com/m/guide/apiguide/04/ka10051
- The captured `ka90005` and `ka20001` time values are row-level intraday time values in the payload, not documented here as response-generation metadata.
- No official evidence has been established that these row-level time fields represent the timestamp of the complete REST response or can satisfy the Gateway's exact Provider Source-Time contract.

## Engineering decision

Do NOT:
- map `cntr_tm` or `tm_n` directly to capture `source_time`;
- combine a date with a time-of-day and label the result EXACT without an authoritative contract;
- substitute `received_at` or `capture_completed_at`;
- weaken the 300-second freshness gate;
- rerun the Production Writer merely to repeat the same missing metadata observation.

The current `RawCaptureBuilder.build_rest_capture()` explicitly sets `source_time_raw=None`, `source_time=None`, and `source_time_quality="MISSING"`. Storage persists those values. This matches the six observed rows and the Shadow fail-closed result.

## Minimum next path

1. Identify an existing Gateway source/transport path that receives a documented authoritative provider event timestamp (for example, a timestamped real-time event), and determine whether it is already within the approved N2-E scope.
2. If no such approved source path exists, record the REST snapshot endpoints as unable to prove exact response Source-Time under the current contract. Do not fabricate an implementation.
3. Any new Production capture or runtime transition requires separate bounded approval.
4. Preserve Main, PR status, running Gateway processes, DB/WAL/SHM, manifests, and existing worktrees.

## Safety / state

- Candidate branch only; this is a documentation checkpoint.
- No Main changes, PR merge/retarget, Actions, credential access, OAuth request, Production API request, DB write, process restart, or order execution.
- Existing fail-closed policy and `execution_enabled=false` / `orders_authorized=false` remain unchanged.
