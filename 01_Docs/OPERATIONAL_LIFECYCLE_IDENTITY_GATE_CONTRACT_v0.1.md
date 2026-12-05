# Operational Lifecycle Identity Gate — Design and Evidence Contract v0.1

Status: DESIGN ONLY / NOT IMPLEMENTED / NOT AUTHORIZED  
Date: 2026-12-05  
Base: `30dee569198616128d4e539b0a5189e77ba83ecd`
Related work: PR #198 (C4-5C-4), PR #199 (C4-5C-5), PR #200 (Provider Contract Inventory), PR #201 (Synthetic Application composition)

## 1. Decision and scope

This document defines a future, separately approved **Operational Lifecycle Identity Gate (OLIG)**. It does not implement the gate, connect it to `StorageIngestionHost.start()`, change Ops behavior, enable a provider, issue an approval, or authorize any process/network activity.

The gate's only future responsibility is to decide whether a narrowly scoped, authenticated, unexpired, one-time operator authorization and its required evidence packet are valid **before** a separately owned lifecycle controller is permitted to request one named operation.

The gate MUST NOT:
- mint, infer, broaden, or self-approve operator authorization;
- start/stop/restart Storage Host, Consumer, Adapter, a scheduler, a provider, or a process;
- create token providers, transports, sockets, REST/HTTP/WebSocket clients, database connections, writers, collectors or runners;
- perform OAuth, Kiwoom REST/TR/WebSocket, localhost Adapter/Consumer calls, market capture or orders;
- enable endpoint registries, alter Ops settings, modify credentials, or enable execution;
- treat a Fake/Synthetic pre-start result, a historical Production validation, a GitHub review, CI result, or an evidence hash as activation authority.

**C4-5C-5 is not this gate.** C4-5C-5 is an inspection-only Synthetic/Fake graph check. Its digest is a compact fingerprint of selected descriptors; it is not a signed attestation, canonical process identity, durable authorization, or a replay/TOCTOU control.

## 2. Governing current constraints

The source contracts reviewed for this design establish the following:

1. `StorageIngestionRuntime` owns the sole Store, sequence allocator, realtime backend and central StorageWriter. It validates Collector injection points, starts the Writer, then injects it into REST `_storage_writer` and Realtime `_storage_submitter`.
2. `StorageIngestionHost` owns Host-runner tasks, Host-gated REST work, attached Scheduler shutdown and the Runtime lifecycle. It does not construct transports, tokens, network sessions or Ops processes.
3. Existing Ops launcher scripts own/report Adapter and Consumer only. They do not start, report or stop StorageIngestionHost.
4. `storage_ingestion_host_v0.1.json` currently specifies `enabled=false`, `activation_authorized=false`, `mode=SYNTHETIC_ONLY`, `production_path_allowed=false`, `network_start_allowed=false`, `oauth_allowed=false`, `live_subscription_allowed=false`, `execution_enabled=false`, and `orders_authorized=false`.
5. `ops_config_v0.1.json` preserves `mode=READ_ONLY`, `auto_start=false`, `openapi_login=MANUAL_INTERACTIVE`, `execution_enabled=false`, `orders_authorized=false`, and Consumer Market Capture disabled by default.

These values remain unchanged. This design creates no exception to them.

## 3. Responsibility separation

| Role | Responsibility | Forbidden responsibility |
|---|---|---|
| Requester / operator | Creates a request for one exact operation and supplies evidence references | Approving own request or broadening scope at runtime |
| Independent approver | Authenticates and signs the exact approval envelope | Running the operation, signing on behalf of requester, reusing an earlier approval |
| Identity verifier | Verifies signer identity against an independently maintained trust policy | Issuing approval or changing trust roots |
| Evidence verifier | Checks evidence manifest, digests, timestamps, scope, source lineage and freshness | Treating missing evidence as PASS |
| Lifecycle Identity Gate | Returns a scoped decision and audit receipt | Constructing components or invoking lifecycle methods |
| Lifecycle controller (future, separate component) | Consumes a valid one-time receipt and requests only the named operation | Expanding scope or bypassing a failed gate |
| Adapter operator | Retains interactive Windows Adapter login/process ownership | Being silently started/stopped by Storage Host |
| Consumer API | Retains its independent ConsumerRuntime lifecycle | Being used as a substitute Storage Host or Raw Writer owner |

### Separation of duties

- Requester and approver identities MUST be distinct.
- The approver MUST be an authenticated human identity whose authority is resolved through an independently provisioned trust policy.
- A GitHub repository write permission, PR review, commit signature, chat message, or possession of a local config file is not by itself an operational approval identity.
- The two-person project model requires the second person to perform approval; self-approval is DENY.
- Any emergency override requires a separately designed and reviewed policy. No emergency override is defined by v0.1.

## 4. Authorization envelope

A future approval MUST be a signed, canonical, versioned envelope. The exact wire format and cryptographic implementation are not selected by this document. The contract fields are:

| Field | Required meaning |
|---|---|
| `schema_version` | Exact version of the authorization schema |
| `approval_id` | Globally unique, non-reusable identifier |
| `nonce` | High-entropy single-use challenge bound to this approval |
| `requester_subject` | Authenticated requester identity |
| `approver_subject` | Independently authenticated approver identity; must differ from requester |
| `approver_key_id` | Identifier resolving to a currently trusted signing key |
| `signature_algorithm` | Explicit allowlisted algorithm identifier; no algorithm negotiation or downgrade |
| `repository` | Exact repository identity |
| `base_sha` / `candidate_sha` | Exact ancestry and candidate commit; symbolic branch names are insufficient |
| `artifact_manifest_sha256` | Digest of canonical evidence/artifact manifest |
| `environment` | Explicit environment label; no implicit DEMO/PRODUCTION default |
| `operation` | One enumerated lifecycle operation, not a wildcard |
| `provider_scope` | Exact provider family, endpoint class, symbols/subscription identifiers, or Adapter bridge scope |
| `host_instance` | Expected host identity and instance scope |
| `config_digest` | Exact configuration digest, excluding secret values |
| `not_before` / `expires_at` | UTC authorization interval with strict expiry |
| `max_duration_sec` | Maximum allowed operation duration |
| `resource_limits` | Explicit queue, batch, cadence, retry, request and capture ceilings applicable to the operation |
| `safety_flags` | Explicit false values for execution and order permissions; any attempt to set true is DENY under this project contract |
| `reason` | Human-readable purpose and accepted risk |
| `signature` | Signature over canonical bytes of every preceding field |

The envelope MUST bind the request to an immutable candidate SHA and configuration/artifact digests. An approval for one candidate, environment, provider, symbol set, time window or operation MUST NOT authorize another.

A missing, malformed, ambiguous, untrusted, expired, revoked, replayed, or out-of-scope envelope is DENY.

## 5. Evidence manifest contract

The evidence manifest is separate from the signed authorization envelope. The signer approves the digest of the exact manifest, not a mutable folder or branch name.

Required top-level sections:

1. **Source identity:** repository, base SHA, candidate SHA, merge-base/ancestry result, exact changed paths, source file digests, and generated artifact digests.
2. **Configuration identity:** schema version, non-secret config digest, effective default-deny values and config provenance. Secret values MUST NOT appear.
3. **Host identity:** OS/build, executable path and digest, executable signer/publisher identity if available, process owner SID, service/task identity where applicable, PID plus process creation time, parent identity, and host instance nonce. PID alone is insufficient.
4. **Provider composition:** exact Collector/Runner/Scheduler references and provider families; injection contract version; owner and close semantics; no hidden alternate Writer/DB ownership.
5. **Storage contract:** exactly one Runtime/Store/Allocator/Realtime backend/Writer ownership graph; schema version; disk floor; queue/capture ceilings; recovery/cursor semantics; session-finalization requirements.
6. **Lifecycle evidence:** pre-start state, Writer-before-Runner ordering, Runner and Scheduler ownership, stop/drain ordering, close callbacks, failure/rollback behavior and idempotency results.
7. **Safety evidence:** execution/order false, endpoint registry deny/default status, network/OAuth/subscription flags, Consumer separation, Adapter ownership, and absence of activation side effects during preflight.
8. **Validation evidence:** exact tested SHA, command, environment, exit status, test totals, skipped/failed counts, warnings, clean worktree, compile/diff evidence and operator transcript reference.
9. **Operational readiness evidence:** monitoring owner, alert routes, disk/queue thresholds, stop conditions, retention policy, incident contact and rollback/stop authority.
10. **Provenance:** evidence creator, collection time, source URI/path, digest algorithm, signature or trusted timestamp where required, and freshness class.

### Evidence classes — never collapse them

| Class | What it proves | What it does not prove |
|---|---|---|
| Source-reviewed | Declared source contracts and code shape at an exact SHA | Runtime behavior |
| Synthetic-tested | Fake/in-memory lifecycle and ordering behavior at an exact SHA | Provider connectivity or Production readiness |
| Offline-preflight | Local config, binary and dependency checks without activation | Live provider response or operational health |
| Operational identity | Actual host/process/account/binary identity observed at a bounded time | Permission to start |
| Live bounded observation | The specifically authorized response/behavior in its time window | Continuing health or general permission |
| Approval | A distinct trusted approver authorized one exact request | That prerequisites are true unless the evidence verifier separately proves them |

A successful test count is not a Production evidence class by itself. Historical Production journals are historical, bounded evidence, not current health or current authorization.

## 6. Gate evaluation order

A future gate MUST evaluate in this order and stop at the first denial. No provider, lifecycle or side-effecting method may be invoked during evaluation.

1. **Schema and signature:** parse canonical envelope; reject unknown critical fields, duplicate keys, invalid encoding, unsupported algorithms, invalid signature, untrusted key or invalid signer identity.
2. **Separation of duties:** prove requester and approver are distinct and the approver is authorized for this exact environment/operation.
3. **Trust/revocation:** verify key validity, key rotation/revocation, approver suspension and policy version using an independent trust source.
4. **Time:** verify `not_before <= now < expires_at`, maximum duration and clock health; fail closed on untrusted clock or excessive skew.
5. **Scope binding:** match repository, candidate SHA, config digest, host identity, environment, operation, provider and resource limits exactly.
6. **Evidence completeness:** verify all required manifest entries, hashes, source lineage, freshness and provenance; reject placeholders and unproven claims.
7. **Readiness policy:** require every prerequisite relevant to the requested operation to be explicitly PASS. UNKNOWN, NOT_PROVEN, BLOCKED, STALE, SKIPPED_REQUIRED or inconsistent evidence is DENY.
8. **Safety policy:** verify execution/orders remain false, endpoint registries remain deny-by-default unless the separately approved request explicitly names a permitted read-only operation, and no prohibited process ownership is crossed.
9. **Replay prevention:** atomically claim `approval_id + nonce + candidate_sha + operation` in a durable, access-controlled, append-only approval ledger. A duplicate or unavailable ledger is DENY.
10. **Decision receipt:** issue a signed, short-lived `ALLOW_ONCE` or `DENY` receipt tied to the exact authorization and evidence digests. The receipt MUST NOT be reusable or transferable to another host/process.

**No ALLOW when replay prevention, protected signer identity, trusted time, or audit durability are unavailable.** A local boolean, environment variable, JSON flag, or file existence check is not a substitute.

## 7. Decision vocabulary and state model

The gate decision is not a lifecycle state:

- `DENY`: a required condition is false, missing, stale, invalid or unknown.
- `ALLOW_ONCE`: all checks passed for exactly one operation and the durable nonce claim succeeded.
- `EXPIRED`: the signed envelope is outside its validity window.
- `REPLAYED`: approval or nonce was already claimed.
- `REVOKED`: trust key, signer or approval has been revoked.

Future lifecycle controller states (not implemented here):

`NOT_REQUESTED -> PREFLIGHTED -> APPROVAL_VERIFIED -> RECEIPT_CLAIMED -> START_REQUESTED -> RUNNING -> STOPPING -> CLOSED`

Failure paths terminate in `DENIED` before start, or `FAILED_STOP_REQUIRED` after a controller has accepted a valid one-time receipt. The gate MUST NOT automatically retry a denied or failed operation.

The `ALLOW_ONCE` receipt is not a durable general-purpose bearer token. It is bound to the consuming controller instance, host identity, process creation identity, operation, candidate SHA, config digest and short expiry. A failed/uncertain claim is DENY, not a retry permission.

## 8. Failure and stop conditions

Any of the following is a hard deny/stop condition:

- signature, signer identity, trust root, revocation or separation-of-duties cannot be proven;
- candidate SHA, binary hash, config digest or host/process identity differs from approval;
- evidence is missing, stale, unsigned where signature is required, inconsistent or not attributable;
- provider/Collector/Runner/Scheduler composition is incomplete or has unresolved ownership/injection contracts;
- more than one Store/Allocator/Realtime backend/Writer graph is detected;
- Writer is not RUNNING before any Runner or scheduler worker is permitted to begin;
- a Runner callback owner, close owner, Scheduler or Runtime reference differs from the approved graph;
- Adapter/Consumer lifecycle ownership would be crossed;
- endpoint registry, OAuth, network, live subscription, execution or order scope exceeds the explicitly permitted operation;
- queue, disk, batch, request, reconnect, duration or capture limits are absent or exceeded;
- trusted clock, durable replay ledger, audit sink, protected signing key or revocation check is unavailable;
- a TOCTOU-sensitive identity or configuration value changes after gate evaluation and before the controller consumes the one-time receipt.

No automatic fail-open, fallback to Synthetic PASS, broad approval, infinite retry, or self-healing restart is permitted. Stop/rollback remains owned by the explicitly named lifecycle controller and the operator; Adapter process/login remains operator-owned.

## 9. Provider-family readiness blockers that remain OPEN

This gate cannot waive the existing Provider Contract Inventory. The following blockers remain independent:

### REST
- No approved Host-owned provider factory currently groups SecretProvider, issuer, TokenManager, shared HTTP transport, collectors, request suppliers and close ownership into one declared lifecycle.
- Process availability of credential environment variables is unverified; no credential was accessed for this review.
- REST endpoint Registry remains deny-by-default; no approved schedule/cadence and request-context owner is established.
- The validation tool's standalone Store/Writer must not become a second production storage path.

### 0B/0D Realtime
- Existing validation uses a local token-provider closure; a reusable Host Application provider/lifecycle contract is not proven.
- Approved session, collector, subscription IDs, symbols, endpoint allowlist, refresh/reconnect limits and activation policy are not supplied.
- Existing 0B/0D endpoint registry entries remain disabled.
- Host Runner cancellation, close ownership and transport shutdown must remain explicitly tested; historical Validation composition is not Host-owned Production composition.

### Windows OpenAPI+ Futures
- `OpenApiFuturesCollector` exposes `_submit`, while `StorageIngestionRuntime` currently requires `_storage_submitter` on every member of its `realtime_collectors` tuple. This is an unresolved explicit injection-contract mismatch.
- Production collector remains one-shot `poll_once()`; Host-owned Production poll Runner/cadence contract is not established.
- Durable sequence cursor, restart/recovery, batch/overflow and continuity policy are not approved/configured.
- The Adapter is a separate Windows process; interactive login and Adapter process lifecycle remain operator-owned. Consumer Bridge is not a replacement owner.

### Shared Host / Ops
- Current Storage Host configuration is design/preflight only and is not consumed by `start_gateway.ps1`.
- Existing launcher does not own Storage Host start/status/stop.
- No current evidence proves a production Storage Host process identity, operational DB identity, protected signing-key custody, trusted approval identity, or durable one-time approval ledger.
- C4-5C-4 / C4-5C-5 synthetic evidence does not satisfy these live operational prerequisites.

Until every relevant blocker has a separately reviewed resolution and evidence, a Production request MUST return `DENY`.

## 10. Trust and cryptographic decisions still required

The following are design decisions, not implementation assumptions:

1. Approved signer identity provider and human identity-to-key binding.
2. Protected signing-key custody (approved KMS/HSM or equivalent); private key MUST NOT be stored in the repository, local config, process arguments, logs or ordinary workstation files.
3. Signature algorithm, canonical serialization format and schema evolution policy.
4. Independent trust-root distribution, signer enrollment, key rotation, revocation and emergency suspension.
5. Durable atomic nonce/approval ledger and append-only audit store, including retention and access controls.
6. Trusted time source and maximum clock-skew policy.
7. Host identity attestation source and Windows account/process identity binding.
8. Receipt signing, short expiry, host/controller binding and exactly-once consumption semantics.
9. Evidence freshness windows by evidence class and source.
10. Incident response, revocation propagation, stop authority and recovery after uncertain controller outcome.

No cryptographic provider or key custody design is selected by v0.1. This is intentional because production signing-key protection and operational identity have not yet been proven.

## 11. Required verification before any future implementation

A separate design decision and explicit work authorization are required before code is written. Minimum test contract:

- unsigned, tampered, wrong-key, revoked-key, wrong-signer and same-requester/approver envelope rejection;
- wrong repository/SHA/config/host/environment/operation/provider/symbol/time/limit rejection;
- stale/missing/placeholder evidence rejection;
- unknown field and duplicate canonical-key rejection;
- expiry and untrusted-clock rejection;
- duplicate nonce and concurrent double-claim rejection;
- unavailable approval ledger and audit sink fail closed;
- approval revoked between preflight and receipt consumption;
- receipt consumed on wrong process/host/controller rejected;
- TOCTOU change between check and consume rejected;
- every deny path proves zero constructors, callbacks, lifecycle calls, network, DB, credentials, Adapter or Consumer actions;
- valid synthetic-only envelope tests prove decision logic only, never Production readiness;
- operational controller integration is tested separately with inert fakes and explicit fault injection.

No GitHub Actions workflow is required or authorized by this design document.

## 12. Non-actions in v0.1

- No source-code implementation or runtime wiring.
- No Ops/Consumer/Adapter edits.
- No config or endpoint registry changes.
- No credentials, private keys, KMS, OAuth, network, REST/TR/WebSocket, DB/SQLite, process inspection, login, start/stop/restart, deployment, market capture or orders.
- No GitHub Actions, `main` edit, merge, retarget, Ready transition, or promotion.
- PR #198/#199/#200/#201 are not changed by this document-only branch.

## 13. Exit criteria for design review

This contract is ready for design review only. It is **not implementation-ready** until all of the following are explicitly decided and evidenced:

1. Identity authority, signer enrollment and protected private-key custody.
2. Two-person approval workflow and approver authorization matrix.
3. Canonical signed envelope and schema/version policy.
4. Durable, atomic single-use nonce ledger and append-only audit.
5. Host/process identity attestation and TOCTOU-resistant receipt consumption.
6. Operation taxonomy and exact provider/resource scoping.
7. Provider readiness blockers in Section 9 are resolved independently.
8. Evidence freshness and provenance policy is approved.
9. Failure/stop/rollback ownership is assigned without transferring Adapter/Consumer lifecycle to Storage Host.
10. A separate explicit authorization approves any subsequent implementation effort.

Until then, the only valid Production decision is `DENY`.