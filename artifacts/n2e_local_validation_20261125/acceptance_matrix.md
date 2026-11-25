# N2-E Acceptance Matrix — 2026-11-25

| Criterion | Result | Notes |
|---|---|---|
| Canonical DB path | PASS | Supported CLI binds canonical Consumer path to Writer manifest path. Writer default is per-run; shared DB must be explicit. |
| Manifest | PASS (structural) | Required fields/invariants/key/path consistency checked; provenance not authenticated. |
| Physical file identity | PASS | Windows volume+file-index, same/different files and hardlink alias on synthetic files. |
| Actual SQLite handle identity | NOT PROVEN | Path from PRAGMA database_list is reopened; not SQLite's existing internal handle. TOCTOU remains. |
| Fail closed | PASS (CLI) | Configured CLI requires manifest; direct class construction may omit it and show NOT_CONFIGURED. |
| Poll connection continuity | PASS | Rechecked on schema validation and each polling connection; next-connection replacement detected. |
| Read-only | PASS | mode=ro, query_only=ON, SELECT/schema-only synthetic tests. |
| Source-Time contract | PASS | Main #110 exact Provider Source-Time only, <=300s; no received_at substitute; missing/receive fallback/DERIVED_DATE fail closed. |
| Live Writer–Consumer operational DB | NOT PROVEN | No live process/operational DB/manifest inspected. |
| Overall N2-E | NOT PROVEN | Open-handle binding and live evidence absent. |

## MUST FIX before acceptance
- Establish actual open SQLite handle identity (or explicitly accepted trustworthy equivalent).

## Documented limitations
- Manifest provenance not cryptographically authenticated.
- TOCTOU path replacement window.
- Direct Poller API permits omitted expected identity.
- CloseHandle return value unchecked.
- Original 60-test selection unavailable; precise 26-test suite run.

## Separate authorization
Live observation, process inspection, DB/sidecar access, Poller activation, provider/credential access and lifecycle/config changes require separate explicit approval.
