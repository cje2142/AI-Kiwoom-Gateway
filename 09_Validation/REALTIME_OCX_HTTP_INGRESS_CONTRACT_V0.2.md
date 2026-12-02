# Realtime OCX / Adapter HTTP Ingress Contract v0.2

Status: DESIGN + OFFLINE STRUCTURAL VALIDATION CANDIDATE / NOT RUNTIME-PROMOTED

## Purpose

Bind the existing, already-reviewed 0B/0D field semantics to the actual stock realtime delivery route:

`KIWOOM_OPENAPI_PLUS_OCX callback -> Windows Adapter local HTTP event queue -> Consumer Stock Bridge`

The v0.1 0B/0D normalizers are retained as the semantic projection layer. This v0.2 contract records provenance and transport separately; it does not relabel historical v0.1 source_channel/transport fields or silently promote data quality.

## Contract identifiers

| Field | Value | Meaning |
|---|---|---|
| contract_version | realtime-ingress-0.2 | Version of this ingress envelope |
| upstream | KIWOOM_OPENAPI_PLUS_OCX | Actual upstream event source |
| ingress | WINDOWS_ADAPTER_LOCAL_HTTP | Local Adapter HTTP queue delivery |
| source_endpoint | 0B / 0D | Reused existing Kiwoom realtime field map |
| event_type | TRADE_PRINT / ORDERBOOK_SNAPSHOT | Existing canonical event type |
| source_semantics_ref | realtime-0B0D-0.1.1 | Existing verified field/unit/price-sign semantics |
| continuity_scope | ADAPTER_QUEUE_SEQUENCE_ONLY_NO_PROVIDER_SEQUENCE | Adapter event sequence; not provider sequence proof |

## v0.1 semantic contract reuse

The existing normalizers remain authoritative for:
- 0B FID20 source clock, FID10 current price, FID15 signed trade quantity/side, FID13 cumulative volume, and existing optional fields.
- 0D FID21 source clock, 10-level native FID ordering, direction-prefix price absolute conversion and share quantities.
- source-time date derivation from Asia/Seoul ReceivedAt plus FID HHMMSS.
- Existing normalizer version identifiers and canonical payload structure.

No field meaning, sign rule, unit, price construction, FID ordering, or snapshot schema is changed by this PR.

## v0.2 ingress envelope

The new `ingress_identity` records:
- upstream and actual ingress transport;
- AdapterSequence;
- source endpoint and canonical event type;
- Symbol and Kiwoom RealType;
- Adapter ReceivedAt;
- reused semantic contract version and continuity scope.

It excludes raw FID values, credentials, process details, DB paths and executable paths.

## Structural binding assertions

The v0.2 verifier checks:
1. EventType / RealType / endpoint / canonical type correspondence.
2. Symbol syntax and positive AdapterSequence.
3. Timezone-aware Adapter ReceivedAt and required FID20 (0B) or FID21 (0D).
4. Candidate endpoint, event type, symbol and lineage.store_sequence equality.
5. Candidate ReceivedAt equality with Adapter envelope.
6. Normalizer status remains explicitly OK or PARTIAL.

The candidate's historical `source_channel=KIWOOM_REST` and `transport=WEBSOCKET` are retained unchanged and must not be interpreted as the actual v0.2 ingress identity. The explicit v0.2 envelope is authoritative for ingress provenance.

## Quality and promotion boundary

Structural contract verification is not the same as DIRECT_RUNTIME evidence. The result always records:
- `status=STRUCTURE_VERIFIED`
- `runtime_source_verification=PENDING_DIRECT_RUNTIME`
- no automatic promotion.

The existing quality gate remains fail-closed. 0D incomplete full-depth snapshots remain PARTIAL; missing depth is not synthesized. 0B/0D events remain subject to existing freshness, normalization and continuity quality requirements.

## Evidence still required before changing the quality cap

- Exact source/artifact identity tying the Adapter process to the verified OCX callback implementation.
- A bounded operator-approved, read-only runtime evidence set tying AdapterSequence, EventType, RealType, Symbol, ReceivedAt and FID field IDs to actual Adapter callbacks and Consumer arrivals.
- Source-channel/transport contract review against the concrete Adapter API and event schema.
- Explicit continuity statement limited to Adapter queue sequence; no provider-level gap claim.
- Separate approval for any Consumer source transition or production evidence capture.

The September 28 2026 DIRECT_RUNTIME record is reused for semantic meaning only. Its historical REST/WebSocket ingress does not prove this newer OCX/HTTP path.

## Explicit non-goals

- No Adapter or Consumer start/stop/restart, login, subscription or replay.
- No quality-policy cap removal, DIRECT_RUNTIME promotion or continuity reset.
- No v0.1 normalizer/payload/schema change.
- No DB/SQLite/WAL/SHM access, REST/OAuth/TR/provider request, credentials or orders.
- No Main modification, PR merge, GitHub Actions or deployment.
