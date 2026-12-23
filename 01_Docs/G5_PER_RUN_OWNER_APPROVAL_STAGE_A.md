# G5 per-run Owner Approval — Stage A

Status: **offline validation harness only**.

This implementation is intentionally not connected to the PowerShell G5
Validator or Storage Host service entrypoint. It performs no filesystem,
network, Adapter, database, Activation, SCM, or service operations.

## Delivered scope

- Canonical UTF-8 JSON and SHA-256 request digest.
- Strict allow-list envelope schema; missing/unknown fields rejected.
- Exact binding to candidate HEAD, validator and entrypoint digests,
  SourceIdentity, dedicated G2 DB identity and DB/WAL/SHM hashes, schema,
  cursor/Raw baseline, event cap, service/account, session and expiry.
- Detached signature-verifier protocol. A concrete Ed25519 key-loading and
  trust-store implementation is intentionally deferred pending owner key
  provisioning and key-rotation/revocation rules.
- Approval IDs are constrained to unique-token syntax; only the reviewed
  dedicated G2 target ID is accepted; approval validity is capped at 15 minutes.
- Test-only in-memory consumed-ID store. It is process-local, non-durable and
  non-atomic; it is not an anti-replay authority.

Historical G5 approval #7546845784 and persistent approval #7574725907 are
rejected as per-run G5 authorization.

## Stage B blockers

1. Owner-controlled signing method and pinned public-key governance.
2. Trusted atomic one-use state outside the operator's rollback control
   (e.g. independently controlled approval authority or proven TPM-backed
   monotonic state).
3. Separate explicit approval for operational integration and exact-HEAD
   Windows validation.
4. New per-run Owner approval before any SCM create/start.

No SCM fake is included: the approval layer has no SCM dependency at all.
Passing unit tests cannot be interpreted as Windows service or G5 operational
evidence. G5 remains **HOLD / NOT RUN**.
