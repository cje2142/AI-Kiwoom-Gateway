# N2-E Existing Realtime Source-Time Contract Assessment — 2026-11-17

Status: BLOCKED — EXISTING REALTIME CONTRACT IS DERIVED_DATE, NOT EXACT

## Scope

Read-only inspection of the existing candidate branch source at the time of this checkpoint. No runtime, production API, Credential Manager, database, process lifecycle, or Gateway configuration operation was performed.

Candidate branch: `integration/n2e-credential-provider-source-time-20261116`
Checkpoint purpose: establish whether the existing 0B/0D realtime path can satisfy N2-E's exact Provider Source-Time requirement without inventing timestamps.

## Findings

### Existing REST/WebSocket realtime collector

- `collectors/realtime/endpoint_registry.py` declares:
  - 0B `source_time_fid="20"`
  - 0D `source_time_fid="21"`
  - both endpoints `enabled=False` by default.
- `RealtimeRawCaptureBuilder.build_real_entry_capture()` copies the selected FID into `source_time_raw`, but explicitly stores `source_time=None` and `source_time_quality="MISSING"`.
- `RealtimeFrame.received_at` is assigned by `realtime_websocket.py` using Gateway UTC receive time. It is not Provider time.
- Existing normalizers convert the FID's HHMMSS by combining it with the Seoul calendar date from `received_at`. Their output quality is `DERIVED_DATE`, not `EXACT`.
- Existing quality policy requires `source_time_quality == "DERIVED_DATE"` for this legacy realtime path. This does not satisfy N2-E's EXACT-only contract.

### Existing Windows OpenAPI adapter

- Stock and futures extractors write `ReceivedAt=DateTimeOffset.UtcNow`.
- These event records preserve selected FIDs in `Fields`, but the inspected event records do not establish a Provider-supplied absolute event timestamp contract.
- `ReceivedAt` must not be relabelled or promoted to Provider Source-Time.

### Existing historical validation

- `01_Docs/REALTIME_NORMALIZER_DQ_v0.1.md` and `01_Docs/REALTIME_RUNTIME_VALIDATION_v0.1.md` document 2026-09-28 production validation of 0B/0D, including 33 normalized records ACCEPT/VERIFIED under the legacy `DIRECT_RUNTIME` + `DERIVED_DATE` model.
- `09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md` records source date derived from Seoul `received_at`, FID20/FID21 time-of-day, and transport-only continuity. It does not prove an absolute Provider timestamp.

## N2-E decision

- REST snapshots ka90005 / ka20001 / ka10051: no authoritative response-generation timestamp established by prior payload assessment.
- Existing realtime 0B/0D: Provider time-of-day only; calendar date is derived from Gateway receive date.
- Adapter ReceivedAt: Gateway receive time only.
- Therefore no existing inspected path establishes N2-E `EXACT` Provider Source-Time.

Do not:
- combine receive date + HHMMSS and label it EXACT;
- substitute `received_at` or `capture_completed_at`;
- relax the exact-only freshness gate;
- enable 0B/0D endpoints or restart Gateway processes as part of this investigation;
- rerun Production Writer or write operational DB rows without separate explicit approval.

## Required external evidence / blocker

To proceed, obtain an authoritative Kiwoom contract or provider-delivered field that contains a full event/response timestamp (including date and unambiguous timezone/semantics) for the relevant N2-E endpoints, or a formally approved change to the N2-E timestamp contract. No code-level timestamp promotion is justified before such evidence exists.

## Safety and state

- Main unchanged.
- PR #99 remains Draft/Open/Unmerged.
- No merge, retarget, Actions, production capture, OAuth, credential access, DB write, runtime reconfiguration, restart, or cleanup.
- Trading/execution remains disabled.
