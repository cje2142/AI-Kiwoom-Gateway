# Ops Supabase Relay Design — 2026-09-30

Status: PRE-PROVISION DESIGN VALIDATED / NO PROJECT CREATED / PASS

Design fixed before activation:

- provider: Supabase
- region: Seoul / `ap-northeast-2`
- table: `gateway_status`
- one logical latest-state row: `status_key='primary'`
- publish interval: 60 seconds
- max payload: 32 KiB
- timeout: 3 seconds
- retry count: 2
- queue depth: 1 latest item
- freshness limit: 300 seconds
- relay TTL: 600 seconds
- history table: disabled
- mobile: authenticated SELECT only through RLS
- anonymous access: denied
- mobile INSERT/UPDATE/DELETE: denied
- RPC/control path: denied
- publisher: backend-only Supabase secret key
- broker credential reuse: denied

Current public-doc assumptions verified on 2026-09-30:

- Supabase supports Seoul `ap-northeast-2` as a specific project region.
- Publishable keys are suitable for frontend/mobile use with RLS and Auth.
- Secret keys are backend-only and bypass RLS, so they must never be exposed to the mobile client.
- Free Plan projects may be paused for low activity over a 7-day period; paid projects are not automatically paused for inactivity.

Validation evidence:

- `validate_supabase_relay_design.ps1` -> PASS
- targeted tests -> 6 PASS
- full `08_Tests` regression -> 335 PASS
- previous baseline -> 329 PASS
- project created -> false
- endpoint configured -> false
- credential configured -> false
- database changed -> false
- network attempted -> false
- payload transmitted -> false

Conclusion: schema/access/runtime limits are ready for a future explicit provisioning decision. This validation does not authorize Supabase project creation or network activation.
