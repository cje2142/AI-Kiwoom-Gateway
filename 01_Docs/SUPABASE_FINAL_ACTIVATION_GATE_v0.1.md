# Supabase Final Activation Gate v0.1

Date: 2026-09-30
Status: BLOCKED PENDING OPERATOR DECISIONS / NO PROVISIONING

## Purpose

This is the last non-network gate before any Supabase project may be created.

A PASS at this stage means the project is correctly blocked until explicit operator decisions are supplied. It does not mean activation is authorized.

## Required operator decisions

The following values must remain unresolved until explicitly approved by the operator:

- `operating_mode`: `FREE_ACCEPT_PAUSE_RISK` or `PAID_CONTINUOUS_AVAILABILITY`
- `project_owner`: exact Supabase account/organization owner
- `region`: must be `ap-northeast-2` / Seoul
- `monthly_cost_ceiling_krw`: approved maximum monthly relay cost
- `publisher_secret_storage`: approved local secret-storage location/method
- `mobile_auth_model`: approved mobile authenticated-user model
- `kill_switch_owner`: operator responsible for disabling transport
- `rollback_procedure_approved`: explicit approval of transport-to-NONE rollback

## Hard activation invariants

Even after operator decisions are supplied, provisioning remains prohibited unless all of these are true:

- execution and orders remain disabled
- Gateway core remains localhost-only
- no inbound control path exists
- only remote-safe snapshot data may be published
- no raw market/account/credential data is exported
- exact HTTPS endpoint only; no wildcard/redirect
- publisher secret is independent from Kiwoom credentials
- mobile is Auth + RLS SELECT-only
- SQL/RLS dry-run is PASS
- rollback returns transport to NONE without affecting local Gateway

## Current expected state

All operator decision fields are intentionally unset. Supabase project creation, endpoint resolution, credential creation, SQL execution and network egress remain prohibited.

## Transition rule

Only after the operator explicitly supplies and approves all required decisions may this gate move from `BLOCKED_PENDING_OPERATOR_DECISIONS` to a future provisioning-ready state. That transition requires a separate reviewed change and must not occur implicitly.
