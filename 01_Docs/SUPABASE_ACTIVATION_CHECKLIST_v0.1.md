# Supabase Activation Checklist v0.1

Date: 2026-09-30
Status: PRE-ACTIVATION CHECKLIST / NO PROVIDER CHANGES

## Purpose

Define the exact operator checks required before creating or provisioning the Supabase relay project.

## Operator decisions required

- choose Free-with-pause-risk or paid continuous-availability mode
- confirm Seoul region `ap-northeast-2`
- confirm project ownership/account
- approve monthly cost ceiling
- approve exact project endpoint after creation
- approve local secret-storage location
- approve one mobile Auth user/admin model
- approve rollback and kill-switch procedure

## Provisioning order

1. Create Supabase project in Seoul only after explicit approval.
2. Record exact project URL and keys outside Git.
3. Apply only the reviewed SQL migration.
4. Confirm `gateway_status` table and RLS are enabled.
5. Confirm anonymous access cannot SELECT.
6. Confirm authenticated mobile can SELECT only `status_key='primary'`.
7. Confirm authenticated mobile cannot INSERT, UPDATE or DELETE.
8. Confirm no RPC/control functions or writable command tables exist.
9. Confirm publisher secret is backend-only and broker credentials are not reused.
10. Run one synthetic sanitized payload test before any live Gateway payload.
11. Validate stale/TTL behavior on the mobile reader.
12. Validate revoke/rollback by disabling publisher credential and returning transport to NONE.

## Abort conditions

Abort activation if region is wrong, endpoint ownership is unclear, RLS is disabled, anonymous read is possible, mobile write is possible, secret material is exposed, raw market/account data appears in payloads, or rollback cannot restore transport=NONE.

## Current state

No Supabase project has been created by this workflow. No endpoint/key/credential has been configured and no SQL has been executed against a remote database.
