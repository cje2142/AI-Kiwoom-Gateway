# Supabase Final Activation Gate v0.1

Date: 2026-09-30
Status: READY FOR EXPLICIT PROVISIONING APPROVAL / NO PROVISIONING YET

## Operator decisions completed

- operating mode: `FREE_ACCEPT_PAUSE_RISK`
- project owner: personal email account
- region: `ap-northeast-2` / Seoul
- monthly cost ceiling: 0 KRW initially
- paid upgrade policy: review only if later needed
- publisher secret storage: local `.env`, excluded from Git
- mobile Auth model: owner-only initially; optionally expand to 3-5 users later
- kill switch owner: primary operator only
- rollback procedure: approved

## Approved rollback

On relay/security failure: disable Supabase relay, revoke/rotate relay secret as needed, clear/disable endpoint configuration, return transport to `NONE`, and continue local Gateway operation unchanged.

## Hard invariants

- execution and orders remain disabled
- Gateway remains localhost-only
- no inbound control path
- only remote-safe snapshot data may be published
- no raw market/account/credential export
- publisher secret is independent from broker credentials
- mobile remains Auth + RLS SELECT-only
- SQL/RLS dry-run must remain PASS
- network egress stays OFF until separate explicit provisioning approval

## Current transition state

All operator decisions are complete, but activation is still not authorized. The project may proceed only to a separate explicit provisioning approval step. No Supabase project, endpoint, key, credential, SQL execution or external network connection has been created by this gate.
