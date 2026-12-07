# Storage Host Readiness IPC Contract v0.1

작성일: 2026-12-07 KST  
Status: Design decision / non-operational / implementation not authorized by this document

## 1. Decision

Use a **local Windows Named Pipe request/response control channel** between the parent Storage Host Supervisor and the child Storage Host process.

The child Host remains the sole owner of the exact `StorageIngestionRuntime`, `StorageIngestionHost`, Runner bindings, and Store lifecycle. The parent Supervisor remains the sole owner of the child process handle, Job Object, process identity, and Owner Record. IPC carries only lifecycle/readiness observations and bounded control requests; it does not transfer ownership of Runtime, SQLite, Runner, or OS process handles.

This selects Named Pipes as the minimum Windows-local IPC transport because the approved execution target is Windows and the process must be locally controlled. It avoids introducing a listening TCP port, network binding, port discovery, or firewall surface. This is a design selection, not evidence that a pipe server/client has been implemented or secured.

## 2. Existing contracts retained

The design preserves the reviewed contracts:

- `StorageHostApplication` wraps one already-created Runtime and its exact Host; its `health_snapshot` is the child-side source of truth.
- `StorageIngestionHost` publishes readiness only after Runtime start and all configured Runner readiness waiters complete. A Runner failure moves Host to FAILED and closes the operation gate.
- `StorageHostSupervisor` owns the child process lifecycle and waits through its injected `HostReadiness` port.
- `WindowsProcessBackend` owns the exact suspended process handle and Job Object; the child is resumed only after Job assignment and identity checks.
- `WindowsOwnerRecordStore` remains the exclusive parent-side ownership record. IPC must not create, modify, or clear Owner Records.
- Current Ops Start/Stop scripts remain fail-closed and unwired. No production Composition Root or activation authority is implied.

## 3. Roles and authority

### Parent: Supervisor / pipe client

The parent is authoritative for:
- launched child identity (PID, creation time, executable, configured command fingerprint);
- retained process and Job Object handles;
- startup and shutdown deadlines;
- Owner Record acquisition and exact-match release;
- terminating only the exact child through the retained backend handle.

The parent is not authoritative for Host readiness. It may declare Supervisor READY only after receiving a valid child READY response and re-verifying the exact process identity.

### Child: Host application / pipe server

The child is authoritative for:
- Runtime and Host lifecycle;
- Runner startup/readiness and failure;
- sanitized Host readiness state;
- graceful Host stop request and completed-stop acknowledgement.

The child cannot ask the parent to adopt a process, release an Owner Record, terminate another process, or change activation configuration.

## 4. Pipe identity and security boundary

- Pipe name is deterministic only within a configured local instance namespace, e.g. `\\.\pipe\AIKiwoom.StorageHost.v0_1.<instance-id>`; the actual instance-id must be generated/validated by the authorized Composition Root and must not contain path separators or control characters.
- Server uses local-only Named Pipe semantics; remote clients are rejected (`PIPE_REJECT_REMOTE_CLIENTS` where supported).
- Pipe creation is exclusive. A pre-existing pipe endpoint is a startup conflict; clients must not connect to an endpoint merely because its name matches.
- Pipe ACL is explicit and limited to the configured service/operator security principal(s). Do not use a broad `Everyone`/interactive-user grant. The exact principal and SDDL are deployment inputs and remain an operator-provisioning gate; this document does not invent an account or ACL.
- Child validates the connecting client identity against the configured expected parent identity before accepting control messages. Parent validates the server PID via Named Pipe client/server PID APIs where available, then verifies the child against the retained ProcessIdentity. Pipe name alone is never identity proof.
- No fallback to TCP, loopback HTTP, PID files, shared status files, global events, or process enumeration.
- No secret, token, OAuth credential, provider data, account number, market payload, or SQLite content crosses this channel.

## 5. Minimal wire protocol

Transport: one request followed by one response per message; UTF-8 JSON; bounded message size 4 KiB; protocol version `1`. No streaming, subscriptions, arbitrary RPC, or user-supplied command execution.

Every message has:
- `protocol_version`: integer, exactly `1`;
- `instance_id`: exact configured instance identifier;
- `message_id`: unique opaque request identifier;
- `type`: allow-listed message type;
- `payload`: message-specific object.

Allowed parent-to-child requests:

| Type | Payload | Meaning |
|---|---|---|
| `PING` | `{}` | Liveness/control-channel check only |
| `GET_STATUS` | `{}` | Request sanitized Host state |
| `STOP` | `{ "reason": "..." }` | Ask this Host instance to perform its normal graceful Host shutdown |

Allowed child-to-parent responses:

| Type | Payload | Meaning |
|---|---|---|
| `PONG` | `{ "host_state": "...", "readiness": "..." }` | Liveness response |
| `STATUS` | `{ "host_state": "...", "readiness": "...", "healthy": false, "runners": {} }` | Sanitized snapshot |
| `STOP_ACCEPTED` | `{ "host_state": "STOPPING" }` | Stop request accepted, not yet complete |
| `STOPPED` | `{ "host_state": "CLOSED" }` | Host stop completed |
| `ERROR` | `{ "code": "...", "retryable": false }` | Bounded allow-listed error |

Child may also send an unsolicited terminal `FAILED` event containing only `host_state=FAILED` and a sanitized error code. Parent still confirms process exit independently through the retained process handle; IPC failure does not prove process exit. `STOPPED` is a final flushed response frame and does not imply that the OS process has already exited.

## 6. Readiness state mapping

Child derives status only from `StorageHostApplication.health_snapshot`:

- `NOT_READY`: Host has not begun startup or is stopped.
- `STARTING`: Runtime/Runner startup is in progress.
- `READY`: Host reports `readiness=READY`, `healthy=true`, and every configured Runner is healthy/ready.
- `FAILED`: Host reports failure or a Runner fails after readiness.
- `STOPPING`: graceful shutdown has begun.
- `CLOSED`: Host and Runtime shutdown has completed.

Unknown, missing, malformed, contradictory, stale, or wrong-instance status is never treated as READY.

## 7. Startup handshake sequence

1. Parent checks the Owner Record store for an existing record. Existing live, stale, malformed, or mismatched records fail closed and are not removed automatically.
2. Parent launches the child suspended through WindowsProcessBackend; Job assignment and exact process identity verification complete before resume.
3. Parent constructs the exact `ProcessOwnerRecord` from the retained identity and acquires it with atomic create-if-absent. Failure to acquire triggers exact-child rollback; no second process is adopted.
4. Child starts the pipe server, validates its instance/config identity, then composes and starts the already-authorized Host application. Pipe server availability alone is not readiness.
5. Parent connects only to the expected pipe endpoint and verifies server PID against the retained exact child identity.
6. Parent sends `GET_STATUS` (and may use `PING` for transport liveness).
7. Parent transitions Supervisor to READY only when a fresh response from the same instance reports Host `READY`, `healthy=true`, and the configured Runner set is ready.
8. Parent continuously monitors both the child process handle and the IPC channel. Either confirmed process exit or a valid child FAILED state transitions Supervisor to FAILED; IPC disconnect alone does not trigger PID-based termination or claim process exit.

Readiness deadline is the existing Supervisor startup timeout. Each IPC operation has a smaller bounded I/O timeout; retry is limited to transient connect/read timeouts within the overall startup deadline. No unbounded wait.

## 8. Shutdown sequence

1. Parent sends `STOP` with matching instance/message identifiers.
2. Child transitions the Host operation gate to STOPPING and begins `StorageHostApplication.stop()`.
3. Child sends `STOP_ACCEPTED` while the control channel is still serviced. The response is flushed before the IPC server begins its final teardown phase.
4. Child completes Runner/Host/Runtime shutdown, then sends `STOPPED` (`host_state=CLOSED`) as the final protocol frame. The IPC server remains alive only long enough to flush this response; the child process exits immediately after the flush and server disposal.
5. Parent waits for actual process exit using the retained process handle within the configured shutdown deadline. `STOPPED` is an application acknowledgement, not proof of OS process exit.
6. Parent releases the exact Owner Record only after process exit is positively confirmed.
7. If IPC fails or graceful stop times out, parent may use the existing WindowsProcessBackend/Job Object fail-closed termination policy against the retained exact process handles. It must confirm process exit before releasing ownership. Any unconfirmed exit/cleanup failure preserves the Owner Record and surfaces FAILED for manual reconciliation.

## 9. Failure rules

Fail closed; never infer READY or CLOSED from absence of errors.

- Pipe ACL/access denied, remote client, PID mismatch, wrong instance, duplicate server, malformed JSON, oversized message, unknown type/version, message-id mismatch, or invalid state transition: reject the connection/message and fail startup or mark the channel failed.
- Pipe unavailable before readiness: bounded retry until startup deadline; then supervisor startup rollback.
- Pipe disconnect after readiness: mark readiness unknown/FAILED; do not report healthy. Process state is determined separately from the retained handle.
- Child reports FAILED: Supervisor FAILED; stop Host/process according to the existing exact-identity rollback policy.
- Child process exits before READY: startup fails, with exact child exit observed from the handle.
- Parent crashes: Job Object kill-on-close remains the process-tree cleanup mechanism; Owner Record is preserved for conservative manual reconciliation unless exact process exit and exact record removal conditions are met by a future recovery flow.
- Child rejects STOP or fails to close: parent follows bounded exact-handle/Job policy; never use PID-only taskkill.
- Protocol mismatch: no compatibility guessing; fail closed.

## 10. Explicit non-goals

- No SQLite/Store/Runtime/Runner objects or database paths cross IPC.
- No provider/Adapter/Consumer/OCX, market data, orders, credentials or network requests.
- No remote/network API, HTTP server, dashboard, telemetry stream, or general-purpose RPC.
- No process discovery/adoption, PID-file ownership, or Owner Record semantics change.
- No production ACL creation, account selection, SDDL value, storage-root provisioning, or activation authorization.
- No Start/Stop/Status Gateway script wiring; existing scripts remain deliberately non-launching.
- No live process, Host, Adapter, Consumer, provider or production DB activation in this design stage.

## 11. Minimum implementation slice after separate approval

Implement only these pieces, in order:

1. Protocol value/schema definitions and strict bounded JSON encode/decode with version, instance, message-id and type validation.
2. Child Named Pipe server adapter that maps `GET_STATUS` to the existing Host snapshot and `STOP` to the existing Host stop method.
3. Parent Named Pipe `HostReadiness` adapter implementing `wait_ready`, `wait_failed`, and `stop` through the protocol.
4. Unit tests with fake transport for malformed/oversized/version-mismatch/wrong-instance/message-id mismatch, stale READY, FAILED, timeout, disconnect and STOP acknowledgement ordering.
5. Windows-only isolated Named Pipe tests for local client restriction, ACL denial/allow behavior under provisioned test principals, peer PID verification, and child process identity binding.

Do not wire Ops scripts or create a production Composition Root until the protocol and Windows security tests pass and operator ACL/identity evidence is separately approved.

## 12. Acceptance gates

- No readiness success without a fresh READY status for the same instance and verified child process identity.
- No Host stop acknowledgement before the Host operation gate closes and Runtime shutdown completes.
- No Owner Record release before parent confirms exact child process exit.
- No process termination based on pipe name, PID alone, status payload, or a foreign/unverified process.
- Every wait/read/write/stop has a finite timeout and deterministic failure state.
- Pipe ACL and peer identity checks are explicit and testable on Windows.
- No live Gateway/Adapter/Consumer/Provider/OCX or production storage is used by contract tests.

## 13. Status

**Design decision only.** Named Pipes are selected as the single v0.1 local Windows IPC transport. No source code, operational scripts, process launch behavior, production Composition Root, ACL provisioning, or activation state is changed by this document. G1 remains PARTIAL; G2–G5 remain blocked; production operational readiness remains NOT ESTABLISHED.


## 14. Design review corrections

The startup sequence intentionally matches the current supervisor lifecycle: read/reject an existing owner record, launch and verify the exact child, then acquire the atomic owner record for that identity. If owner acquisition fails, rollback targets only the just-launched retained child identity. No owner identity is invented before process creation.

The shutdown wire sequence distinguishes `STOP_ACCEPTED` (request accepted), `STOPPED` (Host/Runtime reached CLOSED and the final response frame was flushed), and OS process exit (separately observed by the parent through the retained process handle). The child control server remains alive through the final flush, then disposes and exits. Neither acknowledgement is proof of OS process exit.
