# Realtime OCX / Adapter HTTP Ingress — Bridge Wiring v0.2

Status: CODED ON ISOLATED DRAFT BRANCH / WINDOWS EXACT-HEAD VALIDATION REQUIRED / NOT DEPLOYED

## Scope

This change wires the v0.2 contract module into the existing stock Bridge normalization function. Each inbound Adapter stock event is validated before 0B/0D normalization. After the frozen v0.1 normalizer and existing quality evaluator run, the legacy candidate projection is checked and the separate `ingress_identity` plus `ingress_contract_verification` envelopes are attached before ConsumerRuntime ingestion.

## Preserved behavior

- 0B and 0D normalizer versions, FID interpretations, canonical payloads and historical `source_channel=KIWOOM_REST` / `transport=WEBSOCKET` fields are unchanged.
- Existing quality evaluation continues to use `PENDING_DIRECT_RUNTIME`; no quality cap is removed and no VERIFIED/ACCEPT status is inferred.
- AdapterSequence continuity claim remains adapter queue ordering only; it is not provider sequence completeness evidence.
- Existing Bridge poll/cursor/overflow/poison-event handling is otherwise unchanged.

## Fail-closed behavior

- Missing or malformed EventType, RealType, Symbol, positive integer AdapterSequence, timezone-aware ReceivedAt, Fields mapping or FID20/FID21 clock rejects before normalization.
- Candidate endpoint/type/symbol/store_sequence/received_at mismatch rejects before ConsumerRuntime.ingest_event.
- 0D PARTIAL normalization remains PARTIAL; no missing depth is synthesized.

## Validation

Windows exact-HEAD py_compile, focused pytest and diff-check are required. The polling fixture explicitly sets its test cursor to 0 to bypass the production default-start-at-tip behavior. The 0D PARTIAL fixture removes an entire ask/bid depth level because omitted delta and optional FIDs alone do not make full-depth normalization PARTIAL. The legacy malformed-fields diagnostic class remains compatible with RealtimeNormalizationError. No GitHub Actions are run.

## Operational boundary

This is source integration only. It does not change the running process, Adapter, Consumer runner, Ops configuration or Main. No process lifecycle, login, registration, replay/reset, database/SQLite/WAL/SHM, credential, REST/OAuth/TR/provider, order, or live HTTP operation is performed. Current operating process memory provenance remains NOT_PROVEN until separately evidenced.
