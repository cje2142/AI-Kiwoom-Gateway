# Adapter Source Identity and Stream Epoch Contract v0.1

작성일: 2026-12-06 (KST)
Status: implementation candidate; exact-head Windows validation pending.

## Decision

Adapter source identity is a process-scoped stream identity, not a hostname, PID, login session, Storage session, or Adapter version string.

The canonical format is:

`<source_installation_id>/<stream_epoch_id>`

- `source_installation_id` is a non-empty UUID supplied by the operator through `--source-installation-id`. The operator retains this value for the managed installation outside the repository.
- `stream_epoch_id` is a new random UUID generated once by Adapter `Program.Main` for each process start.
- `source_identity` is the normalized installation UUID, a slash, and the process epoch UUID.

The Adapter may continue to run without an installation UUID for its existing non-Storage diagnostics. In that mode it reports `SourceIdentity=null`; Core's Storage client rejects the events batch and capture cannot proceed.

## Propagation and enforcement

1. Adapter `GET /status` exposes `SourceInstallationId`, `StreamEpochId` and `SourceIdentity`.
2. The futures realtime batch response exposes `source_identity`, including when the event buffer is empty.
3. Every futures event carries `SourceIdentity`; the Adapter event store rejects an event whose identity differs from its own epoch.
4. Core rejects a missing batch identity and rejects any event whose identity differs from its batch envelope.
5. Collector compares the batch identity with the exact Runtime-injected `source_identity`. A mismatch returns `RESET_REQUIRED` before Raw submission.
6. Raw payload, request context, metadata and validation retain the source identity.

## Restart and cursor semantics

- The identity remains constant across multiple Storage capture sessions while the same Adapter process stays alive.
- Every Adapter process restart generates a new `stream_epoch_id` and therefore a different `source_identity`.
- The old checkpoint key must not be used by the new process epoch.
- The Adapter sequence counter and 4096-event buffer remain process-local. This implementation does not claim durability or sequence continuity across restart.
- A new epoch requires source/installation verification and a separately controlled Gate B checkpoint bootstrap using eligible Raw coverage. The implementation does not create a zero checkpoint or automatically reset/rebase the old checkpoint.
- A changed source identity, empty identity, event/envelope mismatch, buffer overflow, sequence gap, missing checkpoint or stale checkpoint is fail-closed.

## Evidence boundary

The operator-provisioned UUID establishes a managed local installation label; it does not authenticate the OCX vendor binary or prove that a particular `khopenapi.ocx` file belongs to the active Adapter process. Vendor/file attribution, install registry evidence, deployment ownership and operational DB identity remain independently required Gate C evidence.

## Synthetic validation required at the changed HEAD

- C# Adapter self-test verifies GUID normalization, process epoch binding, event-store envelope and no OCX instantiation.
- Python client test verifies batch identity and per-event identity matching, plus missing identity rejection.
- Collector tests verify identity match allows normal synthetic persistence and a changed epoch stops before Writer submission.
- Raw builder test verifies the identity is retained in the Raw payload and provenance metadata.
- Existing #206 / #207 / #209 validation results remain historical baselines and are not relabeled as validation of this changed HEAD.

## Non-actions

No Adapter or Consumer process start, login, subscription, network polling, production DB/WAL/SHM access, migration, checkpoint bootstrap, GitHub Actions, Main update, PR merge or execution/order path is included.
