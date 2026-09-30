# TLS Relay Provider Selection v0.1

Date: 2026-09-30
Status: DESIGN CANDIDATE SELECTED / PROVIDER NOT ACTIVATED

## Decision

Preferred design candidate: `SUPABASE_SEOUL`

Alternates retained for fallback review: `CLOUDFLARE_WORKERS_KV`, `FIREBASE_RTDB_SINGAPORE`.

This selection is design-only. No account, project, endpoint, key, credential or network path is created or authorized.

## Why Supabase fits the current contract

The design requires an exact regional deployment option, independent publisher/mobile credentials, read-only mobile authorization, simple latest-state storage and straightforward revocation/rollback. Supabase supports a specific Seoul region, project API endpoints, publishable and secret API keys, Auth, and Row Level Security.

The intended future design is one small `gateway_status` table with one logical latest-state row. The local publisher would overwrite/upsert sanitized status only; the mobile client would have SELECT-only access through Auth + RLS.

## Important activation caveat

Free-plan projects can be paused after low activity. Real activation must therefore choose one of two explicit operating modes: a paid non-pausing plan, or operator acceptance of free-plan pause risk. The project must never depend on artificial keepalive traffic solely to evade provider policy.

## Candidate comparison notes

Cloudflare Workers + KV remains attractive for very low operational complexity and no egress charge, but KV is globally distributed by default and the free write quota is 1,000 writes/day. This can constrain frequent latest-state updates.

Firebase Realtime Database is simple and has generous no-cost storage/download limits, but its documented Asia region is Singapore rather than Seoul.

## Future Supabase architecture

- region: Seoul / `ap-northeast-2`
- one latest-state table, no raw market data
- publisher: backend-only secret credential, stored only on the local PC secret store/environment
- mobile: publishable key + authenticated user session
- RLS: mobile SELECT only; no INSERT/UPDATE/DELETE
- publisher writes only sanitized payload columns or a validated JSON document
- no remote command/control table or RPC
- TTL/history: latest state preferred; any history must remain explicitly bounded
- audit: local redacted audit only; no payload body logging
- rollback: revoke publisher secret, disable endpoint config, return transport to NONE

## Activation gate remains closed

Before creating a real Supabase project, the operator must approve plan/cost mode, region, project ownership, exact endpoint, secret storage, Auth user model, RLS policy, payload schema, publish cadence, timeout/retry limits, TTL/history choice, kill switch and rollback procedure.
