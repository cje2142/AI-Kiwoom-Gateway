# G2–G5 Read-only review — 2026-12-08

Scope: use existing evidence and non-mutating local inspection only. No Storage target was created, no DB/WAL/SHM was opened, and no Adapter/OCX process or network session was started.

## G2 — Storage target / Gate A

- Initial inspection found no candidate path; a later G2 follow-up created the empty `D:\chatgpr\AI-Kiwoom-Gateway\runtime_data\storage_host_v0.1` and `raw_segments` directories. No database or segment files were created.
- D: is NTFS with 209,357,209,600 bytes free. Both new directories are ordinary directories, not reparse points.
- The new root has protected ACL inheritance and grants FullControl only to `DESKTOP-OP59I5G\CJE`, `BUILTIN\Administrators`, and `NT AUTHORITY\SYSTEM`. The child inherits those permissions.
- The new directory owner is `DESKTOP-OP59I5G\CodexSandboxOffline`. Windows refused owner transfer to CJE because this process lacks `SeSecurityPrivilege`; no bypass was attempted. The current process identity is not the intended Gateway identity.
- No backup/restore owner or evidence, restore rehearsal, or non-production effective write probe as CJE has been demonstrated. **G2 remains BLOCKED.**

## G3 — Adapter / Gate C

- Candidate OCX file: `C:\OpenAPI\khopenapi.ocx`.
- Observed metadata: 492,928 bytes; file/product version `1.0.0.1`; SHA-256 `E73CD5FF2784892F0B6BC70D6D6C8C8CA1854C4E21E75F4B4A5FE38BE02A7C6A`.
- This does not establish vendor/install attribution, matching executable/registry deployment, or a running Adapter's StreamEpochId/SourceIdentity. **BLOCKED.**

## G4 — durable cursor / Gate B

- No confirmed dedicated Raw DB target exists; no production DB or cursor was accessed.
- Raw coverage and an owner-reviewed one-time `(SourceIdentity, collector_id)` bootstrap are absent. Do not infer a zero/default or reuse historical sequences. **BLOCKED.**

## G5 — read-only acceptance

- No live session was started.
- Exact-HEAD live receipt, continuity/overflow, SourceIdentity match, atomic Raw+cursor persistence, and clean-shutdown evidence remain **NOT RUN**.

## Recommendation

Do not promote or activate. Provision a dedicated root with a narrow ACL for the actual interactive Gateway identity and establish volume and backup/restore evidence. Then review Gate C identity and Gate B coverage before considering one bounded read-only acceptance window. G1 parent-termination containment is also still unresolved.
