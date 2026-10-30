# PROJECT INSTRUCTIONS — AI Kiwoom Gateway

1. This project is a shared infrastructure layer. It must not contain Market Master or Trading Master strategy logic.
2. Keep Kiwoom-specific fields behind versioned adapters and schemas.
3. Separate cross-platform Core from the Windows-only OpenAPI+ adapter.
4. No consumer may read broker-native FIDs/TR fields directly without normalization metadata.
5. Every field requires source, API/TR/FID or field name, unit, sign convention, timestamp semantics and verification status.
6. Data quality states are explicit: VERIFIED / PARTIAL / STALE / MISSING / INVALID.
7. Never silently reuse stale values.
8. Preserve source timestamp and local receive timestamp separately.
9. Raw tick/order-book streams remain local by default; publish compact normalized snapshots/features upstream.
10. Never commit App Keys, App Secrets, tokens, account numbers, passwords or personal account data.
11. Bind local OpenAPI+ transport to localhost by default; remote access requires an explicit secure transport.
12. Reconnect, heartbeat, duplicate-event protection and gap detection are mandatory before paper/live use.
13. Execution/order functionality is a separate capability and remains disabled until explicitly authorized and validated.
14. Schema changes require version bumps and backward-compatibility review.
15. Observation -> Evidence -> Interpretation -> Validation remains the validation discipline.
16. Remote Desktop Commander efficiency policy: target roughly 20-30% fewer tool calls versus the prior iterative workflow without reducing execution speed, safety, or validation quality. Batch compatible file reads, edits, tests, status checks, and audits when practical; avoid duplicate reads and unnecessary intermediate output polling; reuse already verified context within the same work cycle. Do not combine steps when isolation is needed for fault diagnosis, safety gating, or authoritative evidence.


## Shared Gateway runtime policy

The OpenAPI+/Gateway runtime is shared across downstream projects.

Mandatory operating reference:
`01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`

Key rule:
If Adapter is READY / PRODUCTION, downstream projects must reuse the existing session and must not restart/relogin merely to recover one consumer feature or bundle. Recover the lowest failed layer first.

17. Shared Gateway machine-readable coordination is mandatory before planned lifecycle changes. Use `10_Ops/scripts/shared_gateway_state.ps1` and `shared_gateway_guard.ps1`; if the shared session is reusable, downstream projects must not restart/relogin. Protected Trading Market checkpoints require operator review for lifecycle changes.

18. Downstream shared-runtime lifecycle actions must use `10_Ops/scripts/controlled_gateway_action.ps1`. Use preflight-only by default; `-Execute` is required for process control. Healthy reusable sessions block Adapter restart/relogin. Consumer-only failure should use CONSUMER_RECONNECT. Raw start/stop scripts remain Gateway-owned low-level primitives.

## Canonical Local Working Path

- Project: `AI-Kiwoom-Gateway`
- Exact authorized local working path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\`
- Use this exact absolute path as the project's canonical local workspace. Do not infer, rename, normalize, or substitute the folder name.
- Verification folders, backups, and Git worktrees are separate task-specific locations and do not replace this canonical path.
- Before local operations, verify the path and repository identity. If the exact directory is missing or ambiguous, stop rather than creating a substitute.
