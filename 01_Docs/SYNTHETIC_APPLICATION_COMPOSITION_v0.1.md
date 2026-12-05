# Synthetic Three-Family Application Composition v0.1

Status: SYNTHETIC COMPOSITION CONTRACT ADDED / OPENAPI FUTURES INJECTION BLOCKER IDENTIFIED / RUNTIME TEST NOT EXECUTED  
Date: 2026-12-05  
Base: PR #180 HEAD `e3ae060cb59f2fdd2b5d2c967387a28f0f4fe62b`

## 1. Purpose

Exercise the ordering contract across REST, 0B/0D Realtime and Windows OpenAPI+ Futures without creating a real credential provider, issuing OAuth, opening HTTP/WebSocket connections, contacting the Adapter, reading credentials, or changing the deny-by-default registries.

This is a synthetic integration harness, not an operational Application Factory and not an enablement path.

## 2. Source boundary

The implementation reuses existing ownership boundaries:

- `StorageIngestionRuntime` creates the sole SQLiteStore / allocator / realtime backend / StorageWriter and injects the same Writer into provided REST and Realtime-family Collector objects.
- `StorageIngestionHost` starts Runtime before creating Runner tasks, gates REST operations, owns registered schedulers and closes RunnerBindings before stopping Runtime.
- REST Collector `collect()` is invoked only via Host's registration / operation gate.
- Realtime Runner is the existing `RealtimeSubscriptionRunner` with FakeRealtimeTransport and FakeTokenProvider.
- OpenAPI Futures Collector retains its existing single-batch `poll_once()` interface. A new `SyntheticOpenApiPollingLoop` is explicitly test-only and bounded by `max_polls`; it is not an operational Runner.

No new production provider implementation is introduced.

## 3. Composition graph

```text
Fake REST TokenManager + Fake HTTP Transport
  -> BaseRestCollector (synthetic endpoint resolver only)
  -> Host-registered REST Collector
  -> Host.collect_rest()

Fake Realtime TokenProvider + FakeRealtimeTransport
  -> BaseRealtimeCollector
  -> RealtimeSubscriptionRunner
  -> StorageRunnerBinding

Fake localhost Adapter Client
  -> OpenApiFuturesCollector
  -> SyntheticOpenApiPollingLoop (test-only, bounded)
  -> StorageRunnerBinding

All preconstructed Collectors
  -> StorageIngestionComponents
  -> StorageIngestionRuntime
  -> StorageIngestionHost
```

## 4. Required ordering invariants

1. Composition is inert. Creating providers, collectors, bindings, Runtime and Host must not call token providers, HTTP transports, WebSocket connect/receive, Adapter `events_after`, Collector `collect` / `poll_once` or Runner `run`.
2. Runtime starts Writer before injecting it into REST `_storage_writer` and Realtime-family `_storage_submitter`.
3. Host starts Runner tasks only after Runtime reaches RUNNING.
4. REST requests pass through Host registration and operation gate.
5. Realtime and OpenAPI synthetic runner work starts only after Host.start.
6. Host shutdown closes runner operations and calls each binding's close callback before Runtime.stop.
7. The application never owns or closes the external Windows Adapter process. The synthetic Client close contract belongs to the provider owner, not `OpenApiFuturesCollector`.
8. No collector may keep a pre-Runtime submit callback after injection.

## 5. Synthetic test fixture matrix

| Family | Fake boundary | Exercise | No-live assertion |
|---|---|---|---|
| REST | FakeTokenManager, FakeRestTransport | Host.collect_rest -> Raw -> central Writer | no token or HTTP activity before explicit post-injection Host call |
| Realtime | FakeRealtimeTransport, FakeTokenProvider | existing Runner receives one synthetic REAL frame | no token/connect/send/receive before Host.start |
| OpenAPI Futures | FakeAdapterClient | one poll through `SyntheticOpenApiPollingLoop` | no events_after call before Host.start; max_polls=1 |

The REST resolver is injected only in this test so that the production default Registry remains disabled. It is not a production policy exception.

## 6. Important limitation identified before runtime execution

`StorageIngestionRuntime._validate_component_injection_points()` accepts a Realtime-family collector only when it already has `_storage_submitter`. `OpenApiFuturesCollector` currently owns `_submit`, not `_storage_submitter`. Therefore the shared component slot does not match the existing OpenAPI Futures Collector contract.

This is a real source-level composition mismatch. The synthetic integration test cannot be considered executable / passing until a reviewed, explicit adapter seam is added (or the component family is split to distinguish generic async submitters). Do not hide this with test-only monkey-patching or by mutating private fields in a production composition.

The integration test now expects this mismatch to fail closed during Runtime.start, before the database is opened and before any RunnerBinding starts. This proves the guard only after local execution; from GitHub source review alone it remains an expected assertion, not a test PASS. The current PR therefore records the three-family architecture and the uncovered injection mismatch. Do not claim all three live-compatible Collectors are connected.

## 7. Runtime verification status

No Python test, compileall, local database, OAuth, REST, WebSocket, Adapter call, process start or GitHub Actions workflow was run from this GitHub-only session. The code in this branch has source-reviewed changes only.

The required local command, after resolving the explicit OpenAPI Futures submitter contract mismatch, is:

```powershell
python -m pytest .\08_Tests\integration\test_synthetic_application_composition.py -q
```

Then re-run the existing Storage Runtime, Storage Host and the three Collector focused suites against the exact same HEAD. A passing synthetic test proves fake lifecycle ordering only, not Production readiness.

## 8. Non-actions

- No edits to Main, PR #180 or PR #200.
- No Ops launcher or Ops config edits.
- No Consumer / Adapter task transfer.
- No endpoint registry enablement.
- No credentials, OAuth, REST, TR, WebSocket or Adapter requests.
- No Production DB or runtime data access.
- No process start/stop/restart/login.
- No GitHub Actions run, merge, retarget or promotion.
